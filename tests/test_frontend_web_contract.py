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

    def test_style_css_wraps_footer_and_prevents_vertical_status_squeeze(self):
        css = pathlib.Path("web/static/style.css").read_text(encoding="utf-8")
        html = pathlib.Path("web/templates/index.html").read_text(encoding="utf-8")
        self.assertIn(".upload-status:empty", css)
        self.assertIn(".composer-pill", css)
        self.assertIn('id="composer-plus-btn"', html)
        self.assertIn('id="composer-plus-menu"', html)
        self.assertLess(html.index('class="chat-container"'), html.index('class="input-area"'))
        self.assertLess(html.index('class="input-area"'), html.rindex("</section>"))

    def test_mobile_responsive_drawer_and_media_query_contract(self):
        html = pathlib.Path("web/templates/index.html").read_text(encoding="utf-8")
        css = pathlib.Path("web/static/style.css").read_text(encoding="utf-8")
        js = pathlib.Path("web/static/app.js").read_text(encoding="utf-8")
        self.assertIn('id="sidebar-toggle-btn"', html)
        self.assertIn('id="sidebar-backdrop"', html)
        self.assertIn("@media (max-width: 768px)", css)
        self.assertIn("setSidebarOpen", js)


if __name__ == "__main__":
    unittest.main()
