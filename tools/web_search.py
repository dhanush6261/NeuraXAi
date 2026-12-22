"""Bounded DuckDuckGo HTML web search and untrusted prompt formatting."""

from html.parser import HTMLParser
import re
from urllib.parse import parse_qs, unquote, urlparse

import requests

from core import config
from core.tokens import estimate_tokens
from safety.net import validate_public_url

_SEARCH_ENDPOINT = "https://html.duckduckgo.com/html/"
_USER_AGENT = "NeuraXAi/0.10 (+local-assistant)"


class _DDGResultParser(HTMLParser):
    """Parse DuckDuckGo HTML search result titles, links, and snippets."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.results = []
        self._in_title_link = False
        self._in_snippet = False
        self._current_href = ""
        self._title_parts = []
        self._snippet_parts = []

    def handle_starttag(self, tag, attrs):
        attr_map = dict(attrs)
        classes = set((attr_map.get("class") or "").split())
        if tag == "a" and "result__a" in classes:
            self._in_title_link = True
            self._current_href = attr_map.get("href") or ""
            self._title_parts = []
        elif "result__snippet" in classes:
            self._in_snippet = True
            self._snippet_parts = []

    def handle_endtag(self, tag):
        if tag == "a" and self._in_title_link:
            self._in_title_link = False
            title = re.sub(r"\s+", " ", "".join(self._title_parts)).strip()
            url = _unwrap_ddg_url(self._current_href)
            if title and url:
                self.results.append({"title": title, "url": url, "snippet": ""})
        elif self._in_snippet and tag in ("a", "div", "span", "td"):
            self._in_snippet = False
            snippet = re.sub(r"\s+", " ", "".join(self._snippet_parts)).strip()
            if self.results and not self.results[-1]["snippet"]:
                self.results[-1]["snippet"] = snippet

    def handle_data(self, data):
        if self._in_title_link:
            self._title_parts.append(data)
        elif self._in_snippet:
            self._snippet_parts.append(data)


def _unwrap_ddg_url(raw_href: str) -> str:
    if not raw_href:
        return ""
    href = raw_href.strip()
    if href.startswith("//"):
        href = "https:" + href
    parsed = urlparse(href)
    if parsed.path.startswith("/l/"):
        uddg = parse_qs(parsed.query).get("uddg", [])
        if uddg:
            href = unquote(uddg[0])
            parsed = urlparse(href)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
        return ""
    return href


def parse_search_html(html_text: str, *, limit: int = 5) -> list[dict]:
    """Extract up to limit {title, url, snippet} results from DuckDuckGo HTML."""
    parser = _DDGResultParser()
    parser.feed(html_text)
    parser.close()
    return parser.results[: max(1, limit)]


def search_web(query: str, *, limit: int = 5, allow_disabled: bool = False) -> list[dict]:
    """Search the public web when WEB_ENABLED is True and return bounded results."""
    if not config.WEB_ENABLED and not allow_disabled:
        raise PermissionError("web access is disabled (set NEURAXAI_WEB_ENABLED=true)")
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    capped_limit = max(1, min(int(limit), 10))

    endpoint = validate_public_url(_SEARCH_ENDPOINT)
    response = requests.get(
        endpoint,
        params={"q": query.strip()},
        timeout=config.WEB_FETCH_TIMEOUT,
        allow_redirects=False,
        headers={"User-Agent": _USER_AGENT},
    )
    try:
        response.raise_for_status()
        html_text = response.text
    finally:
        response.close()
    return parse_search_html(html_text, limit=capped_limit)


def format_web_context(results: list[dict], *, max_tokens: int = 1024) -> str:
    """Format web search results into a token-bounded block with [WEB:i] citations."""
    if not results or max_tokens <= 0:
        return ""
    blocks = []
    used_tokens = 0
    for idx, item in enumerate(results, start=1):
        title = (item.get("title") or "").strip()
        url = (item.get("url") or "").strip()
        snippet = (item.get("snippet") or "").strip()
        block = f"[WEB:{idx}] {title}\nURL: {url}"
        if snippet:
            block += f"\nSnippet: {snippet}"
        tokens = estimate_tokens(block) + 2
        if blocks and used_tokens + tokens > max_tokens:
            break
        if not blocks and tokens > max_tokens:
            char_cap = max(80, max_tokens * 3)
            block = block[:char_cap].rstrip() + "..."
            blocks.append(block)
            break
        blocks.append(block)
        used_tokens += tokens
    return "\n\n".join(blocks)


def web_search_text(query: str, limit: int = 5) -> str:
    """Tool-friendly string wrapper for search_web."""
    results = search_web(query, limit=limit)
    if not results:
        return "No web results found."
    return format_web_context(results, max_tokens=config.WEB_MAX_CHARS // 3)
