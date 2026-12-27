"""Render an HTML tree as Markdown."""

from __future__ import annotations

import re
from urllib.parse import urljoin

from .dom import Node

BLOCKS = {
    "address", "article", "blockquote", "body", "details", "div", "dl", "dd", "dt", "figure",
    "figcaption", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "html", "main", "ol",
    "p", "pre", "section", "summary", "table", "ul",
}
SKIP = {"script", "style", "noscript", "template", "head", "title", "input", "select", "textarea"}
BREAK = "\x00"
LIST_START = re.compile(r"(?:- |\d+\. )")


class Renderer:
    def __init__(self, base_url: str = ""):
        self.base = base_url

    def render(self, node: Node) -> str:
        return "\n\n".join(self.blocks(node)).strip() + "\n"

    def blocks(self, node: Node) -> list[str]:
        out: list[str] = []
        run: list[str] = []

        def flush() -> None:
            if text := _tidy("".join(run)):
                out.append(text)
            run.clear()

        for child in node.children:
            if isinstance(child, str):
                run.append(child)
            elif child.tag in SKIP:
                continue
            elif child.tag in BLOCKS or (child.tag != "a" and child.find(*BLOCKS)):
                flush()
                out.extend(self.block(child))
            else:
                run.append(self.inline(child))
        flush()
        return out

    def block(self, node: Node) -> list[str]:
        tag = node.tag
        if re.fullmatch(r"h[1-6]", tag):
            text = _tidy(self.children_inline(node)).replace("\n", " ")
            return [f"{'#' * int(tag[1])} {text}"] if text else []
        if tag == "pre":
            return [self.code_block(node)]
        if tag == "hr":
            return ["---"]
        if tag in {"ul", "ol"}:
            text = self.list(node)
            return [text] if text else []
        if tag == "table":
            return self.table(node)
        if tag == "blockquote":
            inner = "\n\n".join(self.blocks(node))
            return ["\n".join(f"> {line}".rstrip() for line in inner.splitlines())] if inner else []
        if tag == "dt":
            text = _tidy(self.children_inline(node))
            return [f"**{text}**"] if text else []
        return self.blocks(node)

    def list(self, node: Node) -> str:
        items: list[str] = []
        number = int(node.attrs["start"]) if node.attrs.get("start", "").isdigit() else 1
        for item in node.children:
            if not isinstance(item, Node) or item.tag != "li":
                continue
            parts = self.blocks(item)
            if not parts:
                continue
            marker = f"{number}. " if node.tag == "ol" else "- "
            number += 1
            body = parts[0]
            for part in parts[1:]:
                body += ("\n" if LIST_START.match(part) else "\n\n") + part
            pad = " " * len(marker)
            lines = body.splitlines()
            items.append("\n".join([marker + lines[0], *(pad + x if x else "" for x in lines[1:])]))
        return "\n".join(items)

    def table(self, node: Node) -> list[str]:
        rows = []
        for tr in node.find_all("tr"):
            cells = [c for c in tr.children if isinstance(c, Node) and c.tag in {"td", "th"}]
            if cells:
                rows.append([
                    _tidy(self.children_inline(c)).replace("\n", " ").replace("|", "\\|") for c in cells
                ])
        if not rows:
            return []
        width = max(map(len, rows))
        if width == 1:  # a layout table, not data
            return [row[0] for row in rows if row[0]]
        rows = [row + [""] * (width - len(row)) for row in rows]
        lines = [f"| {' | '.join(row)} |" for row in rows]
        lines.insert(1, f"|{' --- |' * width}")
        return ["\n".join(lines)]

    def code_block(self, node: Node) -> str:
        code = node.find("code")
        names = f"{node.attrs.get('class', '')} {code.attrs.get('class', '') if code else ''}"
        language = re.search(r"\b(?:language|lang)-([\w+#-]+)", names)
        text = node.raw_text().strip("\n")
        fence = "`" * max(3, max(map(len, re.findall(r"`+", text)), default=0) + 1)
        return f"{fence}{language[1] if language else ''}\n{text}\n{fence}"

    def children_inline(self, node: Node) -> str:
        return "".join(c if isinstance(c, str) else self.inline(c) for c in node.children)

    def inline(self, node: Node) -> str:
        tag = node.tag
        if tag in SKIP:
            return ""
        if tag == "br":
            return BREAK
        if tag == "img":
            alt = " ".join(node.attrs.get("alt", "").split())
            src = node.attrs.get("src", "")
            return f"![{alt}]({self.url(src)})" if alt and src and not src.startswith("data:") else ""
        if tag in {"code", "kbd", "samp"}:
            text = " ".join(node.raw_text().split())
            return f"`{text}`" if text and "`" not in text else text
        inner = self.children_inline(node)
        if tag in {"strong", "b"}:
            return _wrap(inner, "**")
        if tag in {"em", "i"}:
            return _wrap(inner, "*")
        if tag == "a":
            text = _tidy(inner).replace("\n", " ")
            href = node.attrs.get("href", "").strip()
            if not text:
                return ""
            if not href or href.startswith(("#", "javascript:")):
                return inner
            return f"[{text}]({self.url(href)})"
        return f" {inner} " if tag in BLOCKS or tag == "li" else inner

    def url(self, href: str) -> str:
        return urljoin(self.base, href).replace(" ", "%20").replace(")", "%29").replace("(", "%28")


def _wrap(text: str, mark: str) -> str:
    core = text.strip()
    if not core or core.startswith(mark):
        return text
    lead = " " if text[:1].isspace() else ""
    tail = " " if text[-1:].isspace() else ""
    return f"{lead}{mark}{core}{mark}{tail}"


def _tidy(text: str) -> str:
    lines = (" ".join(line.split()) for line in text.split(BREAK))
    return "\n".join(lines).strip()
