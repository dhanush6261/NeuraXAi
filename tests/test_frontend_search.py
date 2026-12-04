"""Regression checks for browser-side chat search rendering."""
import unittest
from pathlib import Path


APP_JS = Path(__file__).resolve().parents[1] / "web" / "static" / "app.js"
TEMPLATE = Path(__file__).resolve().parents[1] / "web" / "templates" / "index.html"
STYLE = Path(__file__).resolve().parents[1] / "web" / "static" / "style.css"


class TestFrontendSearchContract(unittest.TestCase):
    def test_highlight_marker_pattern_is_parseable(self):
        source = APP_JS.read_text(encoding="utf-8")
        self.assertIn(r"snippet.split(/(<\/?mark>)/)", source)
        self.assertNotIn(r"snippet.split(/(<\\/?mark>)/)", source)

    def test_search_waits_for_typing_and_ignores_stale_replies(self):
        source = APP_JS.read_text(encoding="utf-8")
        self.assertIn("searchTimer = setTimeout(searchSessions, 200);", source)
        self.assertNotIn('searchInput.addEventListener("input", () => searchSessions());', source)
        self.assertEqual(source.count("if (searchId !== latestSearch) return;"), 2)

    def test_search_has_a_clear_button(self):
        source = APP_JS.read_text(encoding="utf-8")
        template = TEMPLATE.read_text(encoding="utf-8")
        self.assertIn('id="clear-session-search"', template)
        self.assertIn("function clearSessionSearch()", source)
        self.assertIn("clearSearchButton.addEventListener(\"click\"", source)
        self.assertIn("::-webkit-search-cancel-button", STYLE.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
