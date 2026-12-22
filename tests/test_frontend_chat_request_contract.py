"""Regression checks for the browser-to-Flask chat request contract."""

from pathlib import Path
import unittest


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "web" / "static" / "app.js"


class FrontendChatRequestContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = SCRIPT_PATH.read_text(encoding="utf-8")

    def test_chat_request_posts_json_with_message_and_memory(self):
        self.assertRegex(self.script, r'fetch\(\s*["\']\/chat["\']\s*,\s*\{')
        self.assertRegex(self.script, r'method\s*:\s*["\']POST["\']')
        self.assertRegex(self.script, r'["\']Content-Type["\']\s*:\s*["\']application\/json["\']')
        self.assertRegex(self.script, r'body\s*:\s*JSON\.stringify\(\s*\{[\s\S]*?message\s*:\s*msg')
        self.assertRegex(self.script, r'body\s*:\s*JSON\.stringify\(\s*\{[\s\S]*?memory\s*:\s*memoryToggle\.checked')

    def test_stop_control_has_an_abort_signal(self):
        self.assertIn("new AbortController()", self.script)
        self.assertRegex(self.script, r'signal\s*:\s*myController\.signal')
        self.assertRegex(self.script, r'controller\.abort\(\)')


if __name__ == "__main__":
    unittest.main()
