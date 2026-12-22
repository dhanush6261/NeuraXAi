"""Stage 9 Task 40 frontend Knowledge Base UI contract tests."""

from pathlib import Path
import unittest


class FrontendRagContractTests(unittest.TestCase):
    def test_kb_toggle_menu_and_chat_payload_contract(self):
        root = Path(__file__).resolve().parents[1]
        page = (root / "web" / "templates" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="kb-toggle"', page)
        self.assertIn('id="kb-picker"', page)
        self.assertIn('id="kb-index-btn"', page)
        self.assertIn('requestJSON("/kb/documents"', script)
        self.assertIn('use_kb: true', script)
        self.assertIn('indexToKnowledgeBase', script)


if __name__ == "__main__":
    unittest.main()
