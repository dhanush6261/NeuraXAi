"""Contract tests for the Stage 10 Web Search UI toggle."""

import pathlib
import unittest


class FrontendWebContractTests(unittest.TestCase):
    def test_index_html_exposes_web_toggle_unchecked_by_default(self):
        html = pathlib.Path("web/templates/index.html").read_text(encoding="utf-8")
        self.assertIn('id="web-toggle"', html)
        self.assertIn("Web Search", html)
        self.assertNotIn('id="web-toggle" checked', html)

    def test_app_js_persists_web_toggle_and_sends_use_web(self):
        js = pathlib.Path("web/static/app.js").read_text(encoding="utf-8")
        self.assertIn("neuraxai.use_web", js)
        self.assertIn('document.getElementById("web-toggle")', js)
        self.assertIn("use_web: true", js)


if __name__ == "__main__":
    unittest.main()
