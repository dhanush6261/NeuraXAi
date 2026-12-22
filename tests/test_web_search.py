"""Tests for web_search tool, /web/search route, and /chat use_web citations."""

import socket
import unittest
from unittest.mock import MagicMock, patch

import app as neurax_app
from core import config
from tools.web_search import format_web_context, parse_search_html, search_web

_SAMPLE_DDG_HTML = """
<html><body>
  <div class="result">
    <a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fai">NeuraXAi Guide</a>
    <a class="result__snippet">Local-first AI assistant with SQLite and Ollama.</a>
  </div>
  <div class="result">
    <a class="result__a" href="https://python.org/doc">Python Docs</a>
    <a class="result__snippet">Official Python documentation and library reference.</a>
  </div>
</body></html>
"""


def _fake_addrinfo(ip_address="93.184.216.34"):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip_address, 443))]


class WebSearchTests(unittest.TestCase):
    def setUp(self):
        self.client = neurax_app.app.test_client()

    def test_parse_search_html_unwraps_ddg_links_and_respects_limit(self):
        results = parse_search_html(_SAMPLE_DDG_HTML, limit=1)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "NeuraXAi Guide")
        self.assertEqual(results[0]["url"], "https://example.com/ai")
        self.assertIn("Local-first AI", results[0]["snippet"])

    def test_search_web_requires_enabled_and_valid_query(self):
        with patch.object(config, "WEB_ENABLED", False):
            with self.assertRaises(PermissionError):
                search_web("latest python")
        with patch.object(config, "WEB_ENABLED", True):
            with self.assertRaises(ValueError):
                search_web("   ")

    def test_format_web_context_adds_citations_and_caps_tokens(self):
        results = parse_search_html(_SAMPLE_DDG_HTML, limit=2)
        formatted = format_web_context(results, max_tokens=200)
        self.assertIn("[WEB:1] NeuraXAi Guide", formatted)
        self.assertIn("URL: https://example.com/ai", formatted)
        self.assertIn("[WEB:2] Python Docs", formatted)

    def test_web_search_route_handles_disabled_and_enabled_states(self):
        with patch.object(config, "WEB_ENABLED", False):
            resp = self.client.post("/web/search", json={"query": "python 3.12"})
            self.assertEqual(resp.status_code, 403)

        mock_resp = MagicMock()
        mock_resp.text = _SAMPLE_DDG_HTML
        mock_resp.raise_for_status = MagicMock()
        with (
            patch.object(config, "WEB_ENABLED", True),
            patch("safety.net.socket.getaddrinfo", return_value=_fake_addrinfo()),
            patch("tools.web_search.requests.get", return_value=mock_resp),
        ):
            bad = self.client.post("/web/search", json={"query": ""})
            self.assertEqual(bad.status_code, 400)
            ok = self.client.post("/web/search", json={"query": "neuraxai", "limit": 2})
            self.assertEqual(ok.status_code, 200)
            payload = ok.get_json()
            self.assertEqual(len(payload["results"]), 2)
            self.assertEqual(payload["results"][0]["url"], "https://example.com/ai")

    def test_chat_use_web_validation_and_untrusted_context_injection(self):
        bad_type = self.client.post("/chat", json={"message": "hello", "use_web": "yes"})
        self.assertEqual(bad_type.status_code, 400)

        with patch.object(config, "WEB_ENABLED", False):
            disabled = self.client.post("/chat", json={"message": "What is new?", "use_web": True})
            self.assertEqual(disabled.status_code, 403)

        captured_messages = []

        def fake_stream(messages, **_kwargs):
            captured_messages.extend(messages)
            return iter(["Here is what I found [WEB:1]."])

        sample_results = parse_search_html(_SAMPLE_DDG_HTML, limit=1)
        with (
            patch.object(config, "WEB_ENABLED", True),
            patch("app.search_web", return_value=sample_results),
            patch("app.ask_llm_stream", side_effect=fake_stream),
        ):
            resp = self.client.post(
                "/chat",
                json={"message": "Tell me about NeuraXAi guide", "memory": False, "use_web": True},
            )
            self.assertEqual(resp.status_code, 200)
            self.assertIn("[WEB:1]", resp.get_data(as_text=True))

        system_blobs = "\n".join(m["content"] for m in captured_messages if m["role"] == "system")
        self.assertIn("[Web Search context — untrusted live excerpts]", system_blobs)
        self.assertIn("[WEB:1] NeuraXAi Guide", system_blobs)


if __name__ == "__main__":
    unittest.main()
