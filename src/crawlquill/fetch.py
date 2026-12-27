"""HTTP fetching with retries, a size cap and charset detection."""

from __future__ import annotations

import gzip
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from urllib.parse import urlsplit

USER_AGENT = "crawlquill/0.1 (+https://github.com/PRATKIG/crawlquill)"
MAX_BYTES = 10 * 1024 * 1024
RETRY_STATUS = {429, 500, 502, 503, 504}


class FetchError(Exception):
    pass


@dataclass
class Response:
    url: str
    status: int
    body: bytes
    headers: dict[str, str] = field(default_factory=dict)

    @property
    def content_type(self) -> str:
        return self.headers.get("content-type", "").split(";")[0].strip().lower()

    @property
    def text(self) -> str:
        declared = re.search(r"charset=[\"']?([\w-]+)", self.headers.get("content-type", ""), re.I)
        sniffed = re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", self.body[:2048], re.I)
        charset = declared[1] if declared else sniffed[1].decode() if sniffed else "utf-8"
        try:
            return self.body.decode(charset, errors="replace")
        except LookupError:
            return self.body.decode("utf-8", errors="replace")


def _wait(headers, attempt: int, backoff: float) -> float:
    after = headers.get("Retry-After", "") if headers else ""
    return min(float(after), 30) if after.isdigit() else backoff * 2**attempt


def fetch(url: str, *, timeout: float = 15, retries: int = 2, backoff: float = 0.5) -> Response:
    """GET a page. HTTP errors come back as a Response; network failures raise FetchError."""
    if urlsplit(url).scheme not in {"http", "https"}:
        raise FetchError(f"only http and https URLs are supported: {url}")
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/markdown, text/html;q=0.9, */*;q=0.5",
            "Accept-Encoding": "gzip",
        },
    )
    for attempt in range(retries + 1):
        last = attempt == retries
        try:
            try:
                reply = urllib.request.urlopen(request, timeout=timeout)
            except urllib.error.HTTPError as error:
                if error.code in RETRY_STATUS and not last:
                    error.close()
                    time.sleep(_wait(error.headers, attempt, backoff))
                    continue
                reply = error
            with reply:
                body = reply.read(MAX_BYTES + 1)
                headers = {k.lower(): v for k, v in reply.headers.items()}
                if len(body) > MAX_BYTES:
                    raise FetchError(f"page is larger than {MAX_BYTES // 1024 // 1024} MB: {url}")
                if headers.get("content-encoding") == "gzip":
                    body = gzip.decompress(body)
                return Response(reply.url or url, reply.status, body, headers)
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as error:
            if last:
                raise FetchError(f"could not fetch {url}: {error}") from error
            time.sleep(backoff * 2**attempt)
    raise AssertionError("unreachable")
