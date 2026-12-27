"""Find the part of a page a reader came for."""

from __future__ import annotations

import re

from .dom import Node

NOISE_TAGS = {
    "script", "style", "noscript", "template", "nav", "footer", "aside",
    "form", "iframe", "svg", "button", "dialog",
}
NOISE_WORDS = {
    "ad", "ads", "advert", "breadcrumb", "breadcrumbs", "consent", "cookie", "cookies",
    "dropdown", "editsection", "headerlink", "portlet",
    "footer", "modal", "navbar", "navigation", "newsletter", "popup", "promo", "related",
    "share", "sharing", "sidebar", "social", "subscribe",
}
NOISE_ROLES = {"navigation", "banner", "contentinfo", "complementary", "dialog", "search"}
MIN_MAIN_CHARS = 200


def _is_noise(node: Node) -> bool:
    if node.tag in NOISE_TAGS or node.attrs.get("role") in NOISE_ROLES:
        return True
    if "hidden" in node.attrs or node.attrs.get("aria-hidden") == "true":
        return True
    if node.tag in {"html", "body", "main", "article"}:
        return False
    names = f"{node.attrs.get('class', '')} {node.attrs.get('id', '')}".lower()
    return bool(NOISE_WORDS & set(re.split(r"[^a-z0-9]+", names)))


def strip_noise(root: Node) -> None:
    """Remove page furniture, but never a block holding most of the page's text."""
    total = len(root.text()) or 1
    for node in list(root.walk()):
        if node.parent is None:
            continue
        in_article = node.tag == "header" and _inside(node, {"article", "main"})
        noisy = _is_noise(node) or (node.tag == "header" and not in_article)
        if noisy and (node.tag in {"script", "style"} or len(node.text()) < total * 0.5):
            node.remove()


def _inside(node: Node, tags: set[str]) -> bool:
    parent = node.parent
    while parent is not None:
        if parent.tag in tags:
            return True
        parent = parent.parent
    return False


def _score(node: Node) -> float:
    """Paragraph text held directly or one level down, discounted by link density."""
    paragraphs = 0
    for child in node.children:
        if isinstance(child, Node):
            if child.tag in {"p", "pre", "blockquote", "ul", "ol", "table"}:
                paragraphs += len(child.text())
            else:
                paragraphs += sum(
                    len(c.text()) // 2 for c in child.children if isinstance(c, Node) and c.tag == "p"
                )
    text = len(node.text()) or 1
    links = sum(len(a.text()) for a in node.find_all("a"))
    return paragraphs * (1 - min(links / text, 1))


def main_content(root: Node) -> Node:
    """Prefer explicit landmarks, then the block with the densest prose, then the body."""
    landmarks = [n for n in root.walk() if n.tag == "main" or n.attrs.get("role") == "main"]
    landmarks = landmarks or root.find_all("article")
    if landmarks:
        best = max(landmarks, key=lambda n: len(n.text()))
        if len(best.text()) >= MIN_MAIN_CHARS:
            return best
    body = root.find("body") or root
    blocks = body.find_all("div", "section", "article", "td")
    if blocks:
        best = max(blocks, key=_score)
        if len(best.text()) >= max(MIN_MAIN_CHARS, len(body.text()) * 0.3):
            return best
    return body


def meta(root: Node, *names: str) -> str:
    for name in names:
        for node in root.find_all("meta"):
            if name in (node.attrs.get("name", "").lower(), node.attrs.get("property", "").lower()):
                if content := node.attrs.get("content", "").strip():
                    return content
    return ""


def title(root: Node) -> str:
    node = root.find("title")
    if node and (text := " ".join(node.raw_text().split())):
        return text
    heading = root.find("h1")
    return heading.text() if heading else ""
