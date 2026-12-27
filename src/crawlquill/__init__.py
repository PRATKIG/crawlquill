"""Turn web pages into clean Markdown for language models."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from .dom import parse
from .extract import main_content, meta, strip_noise, title
from .fetch import FetchError, Response, fetch
from .markdown import Renderer

__version__ = "0.1.0"
__all__ = ["Document", "FetchError", "Response", "convert", "estimate_tokens", "fetch", "scrape"]


def estimate_tokens(text: str) -> int:
    """Rough estimate at four characters per token. Good for ratios, not for billing."""
    return (len(text) + 3) // 4


@dataclass
class Document:
    url: str
    title: str
    description: str
    markdown: str
    source_tokens: int
    tokens: int

    @property
    def saved(self) -> float:
        return max(0.0, 1 - self.tokens / self.source_tokens) if self.source_tokens else 0.0

    def as_dict(self) -> dict:
        return {**asdict(self), "saved": round(self.saved, 4)}


def convert(html: str, url: str = "", *, full: bool = False) -> Document:
    """Convert HTML to Markdown. With full=True, keep navigation and other page furniture."""
    root = parse(html)
    page_title, description = title(root), meta(root, "description", "og:description")
    if full:
        content = root.find("body") or root
    else:
        strip_noise(root)
        content = main_content(root)
    markdown = Renderer(url).render(content)
    if not markdown.strip() and not full:
        return convert(html, url, full=True)
    return Document(url, page_title, description, markdown, estimate_tokens(html), estimate_tokens(markdown))


def scrape(url: str, *, full: bool = False, timeout: float = 15) -> Document:
    """Fetch a URL and convert it. Text and Markdown responses pass through untouched."""
    response = fetch(url, timeout=timeout)
    if response.status >= 400:
        raise FetchError(f"{url} returned HTTP {response.status}")
    text = response.text
    if response.content_type in {"text/plain", "text/markdown"}:
        tokens = estimate_tokens(text)
        return Document(response.url, "", "", text, tokens, tokens)
    if response.content_type not in {"text/html", "application/xhtml+xml", ""}:
        raise FetchError(f"{url} is {response.content_type}, not a web page")
    return convert(text, response.url, full=full)
