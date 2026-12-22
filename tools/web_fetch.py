"""Bounded, SSRF-protected web page fetcher and HTML text extractor."""

from html.parser import HTMLParser
import re
from urllib.parse import urljoin

import requests

from core import config
from safety.net import validate_public_url

_MAX_REDIRECTS = 3
_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
_ALLOWED_CONTENT_TYPES = (
    "text/",
    "application/json",
    "application/xml",
    "application/xhtml+xml",
)
_USER_AGENT = "NeuraXAi/0.10 (+local-assistant)"


class _HTMLTextExtractor(HTMLParser):
    """Extract page title and visible text while ignoring scripts and styles."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._in_title = False
        self.title_parts = []
        self.text_parts = []

    def handle_starttag(self, tag, attrs):
        lower = tag.lower()
        if lower in ("script", "style", "noscript", "svg", "iframe"):
            self._skip_depth += 1
        elif lower == "title" and self._skip_depth == 0:
            self._in_title = True

    def handle_endtag(self, tag):
        lower = tag.lower()
        if lower in ("script", "style", "noscript", "svg", "iframe") and self._skip_depth > 0:
            self._skip_depth -= 1
        elif lower == "title":
            self._in_title = False
        elif lower in ("p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6"):
            self.text_parts.append("\n")

    def handle_data(self, data):
        if self._skip_depth > 0:
            return
        if self._in_title:
            self.title_parts.append(data)
        else:
            self.text_parts.append(data)


def extract_html_text(html_text: str) -> tuple[str, str]:
    """Return (title, normalized_text) from raw HTML."""
    parser = _HTMLTextExtractor()
    parser.feed(html_text)
    parser.close()
    title = re.sub(r"\s+", " ", "".join(parser.title_parts)).strip()
    raw_text = "".join(parser.text_parts)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in raw_text.splitlines()]
    normalized = "\n".join(line for line in lines if line)
    return title, normalized


def _is_allowed_content_type(content_type: str) -> bool:
    mime = content_type.split(";", 1)[0].strip().lower()
    if not mime:
        return True
    return any(mime.startswith(prefix) for prefix in _ALLOWED_CONTENT_TYPES)


def fetch_url(url: str, *, allow_disabled: bool = False) -> str:
    """Fetch a public http/https URL safely and return bounded extracted text."""
    if not config.WEB_ENABLED and not allow_disabled:
        raise PermissionError("web access is disabled (set NEURAXAI_WEB_ENABLED=true)")

    current_url = validate_public_url(url)
    response = None
    for _hop in range(_MAX_REDIRECTS + 1):
        response = requests.get(
            current_url,
            stream=True,
            allow_redirects=False,
            timeout=config.WEB_FETCH_TIMEOUT,
            headers={"User-Agent": _USER_AGENT},
        )
        if response.status_code in _REDIRECT_STATUSES:
            location = response.headers.get("Location", "").strip()
            response.close()
            if not location:
                raise ValueError("redirect response missing Location header")
            current_url = validate_public_url(urljoin(current_url, location))
            continue
        break
    else:
        if response is not None:
            response.close()
        raise ValueError("too many redirects")

    try:
        response.raise_for_status()
        content_type = response.headers.get("Content-Type", "")
        if not _is_allowed_content_type(content_type):
            raise ValueError(f"unsupported content type: {content_type.split(';', 1)[0].strip()}")

        chunks = []
        total = 0
        limit = config.WEB_MAX_BYTES
        for chunk in response.iter_content(chunk_size=16384):
            if not chunk:
                continue
            remaining = limit - total
            if remaining <= 0:
                break
            chunks.append(chunk[:remaining])
            total += min(len(chunk), remaining)
            if total >= limit:
                break
        encoding = response.encoding or "utf-8"
        raw_body = b"".join(chunks).decode(encoding, errors="replace")
    finally:
        response.close()

    mime = content_type.split(";", 1)[0].strip().lower()
    if "html" in mime or not mime and "<html" in raw_body[:512].lower():
        title, body_text = extract_html_text(raw_body)
    else:
        title = ""
        body_text = raw_body.strip()

    max_chars = config.WEB_MAX_CHARS
    if len(body_text) > max_chars:
        body_text = body_text[:max_chars].rstrip() + "\n...[truncated]"

    header = f"URL: {current_url}"
    if title:
        header = f"Title: {title}\n{header}"
    return f"{header}\n\n{body_text}" if body_text else header
