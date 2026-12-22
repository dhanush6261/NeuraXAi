"""Tests for SSRF network guard and bounded web_fetch tool."""

import socket
import unittest
from unittest.mock import MagicMock, patch

import app as neurax_app
from core import config
from safety.net import is_public_ip, validate_public_url
from tools.web_fetch import extract_html_text, fetch_url


def _fake_addrinfo(ip_address):
    family = socket.AF_INET6 if ":" in ip_address else socket.AF_INET
    return [(family, socket.SOCK_STREAM, 6, "", (ip_address, 443))]


def _fake_response(status_code=200, headers=None, body=b"", encoding="utf-8"):
    resp = MagicMock()
    resp.status_code = status_code
    resp.headers = headers or {}
    resp.encoding = encoding
    resp.iter_content.return_value = [body] if body else []
    resp.raise_for_status = MagicMock()
    return resp


class NetworkGuardTests(unittest.TestCase):
    def test_is_public_ip_rejects_private_loopback_and_metadata(self):
        for blocked in ("127.0.0.1", "10.0.0.1", "172.16.0.5", "192.168.1.1", "169.254.169.254", "::1"):
            self.assertFalse(is_public_ip(blocked), msg=f"should block {blocked}")
        self.assertTrue(is_public_ip("93.184.216.34"))

    def test_validate_public_url_blocks_unsafe_schemes_and_local_hosts(self):
        bad_urls = [
            "",
            "file:///etc/passwd",
            "ftp://example.com/a",
            "http://localhost:5000",
            "http://127.0.0.1:11434/api/tags",
            "http://169.254.169.254/latest/meta-data/",
            "http://user:pass@example.com/",
            "http://service.internal/secret",
        ]
        for url in bad_urls:
            with self.assertRaises(ValueError, msg=f"expected ValueError for {url}"):
                validate_public_url(url)

    def test_validate_public_url_blocks_dns_resolving_to_private_ip(self):
        with patch("safety.net.socket.getaddrinfo", return_value=_fake_addrinfo("127.0.0.1")):
            with self.assertRaises(ValueError):
                validate_public_url("https://rebind.example.com/test")

    def test_validate_public_url_allows_public_ip_resolution(self):
        with patch("safety.net.socket.getaddrinfo", return_value=_fake_addrinfo("93.184.216.34")):
            self.assertEqual(
                validate_public_url("https://example.com/docs"),
                "https://example.com/docs",
            )


class WebFetchTests(unittest.TestCase):
    def test_web_fetch_is_registered_in_app_tools(self):
        tool = neurax_app._TOOLS.get("web_fetch")
        self.assertIsNotNone(tool)
        self.assertEqual(tool.name, "web_fetch")

    def test_fetch_url_requires_web_enabled(self):
        with patch.object(config, "WEB_ENABLED", False):
            with self.assertRaises(PermissionError):
                fetch_url("https://example.com")

    def test_extract_html_text_strips_scripts_and_styles(self):
        html = (
            "<html><head><title>NeuraXAi Docs</title>"
            "<style>body{color:red;}</style></head>"
            "<body><h1>Hello</h1><script>alert(1)</script><p>Local AI</p></body></html>"
        )
        title, text = extract_html_text(html)
        self.assertEqual(title, "NeuraXAi Docs")
        self.assertIn("Hello", text)
        self.assertIn("Local AI", text)
        self.assertNotIn("alert(1)", text)
        self.assertNotIn("color:red", text)

    def test_fetch_url_blocks_redirect_to_loopback(self):
        redirect_resp = _fake_response(
            status_code=302,
            headers={"Location": "http://127.0.0.1:5000/secret"},
        )
        with (
            patch.object(config, "WEB_ENABLED", True),
            patch("safety.net.socket.getaddrinfo", return_value=_fake_addrinfo("93.184.216.34")),
            patch("tools.web_fetch.requests.get", return_value=redirect_resp),
        ):
            with self.assertRaises(ValueError):
                fetch_url("https://example.com/start")

    def test_fetch_url_returns_bounded_extracted_text(self):
        html = b"<html><head><title>Sample</title></head><body><p>" + (b"A" * 200) + b"</p></body></html>"
        ok_resp = _fake_response(
            status_code=200,
            headers={"Content-Type": "text/html; charset=utf-8"},
            body=html,
        )
        with (
            patch.object(config, "WEB_ENABLED", True),
            patch.object(config, "WEB_MAX_CHARS", 50),
            patch("safety.net.socket.getaddrinfo", return_value=_fake_addrinfo("93.184.216.34")),
            patch("tools.web_fetch.requests.get", return_value=ok_resp),
        ):
            output = fetch_url("https://example.com/article")
        self.assertIn("Title: Sample", output)
        self.assertIn("URL: https://example.com/article", output)
        self.assertIn("...[truncated]", output)

    def test_fetch_url_rejects_binary_content_type(self):
        bin_resp = _fake_response(
            status_code=200,
            headers={"Content-Type": "application/octet-stream"},
            body=b"\x00\x01\x02",
        )
        with (
            patch.object(config, "WEB_ENABLED", True),
            patch("safety.net.socket.getaddrinfo", return_value=_fake_addrinfo("93.184.216.34")),
            patch("tools.web_fetch.requests.get", return_value=bin_resp),
        ):
            with self.assertRaises(ValueError):
                fetch_url("https://example.com/file.bin")


if __name__ == "__main__":
    unittest.main()
