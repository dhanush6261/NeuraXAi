"""Regression checks for frontend keyboard chat behavior."""

from pathlib import Path
import unittest


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "web" / "static" / "app.js"


class FrontendKeyboardContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = SCRIPT_PATH.read_text(encoding="utf-8")

    def test_shift_enter_keeps_multiline_input_available(self):
        self.assertRegex(
            self.script,
            r'if\s*\(\s*e\.key\s*===\s*"Enter"\s*&&\s*e\.shiftKey\s*\)\s*return\s*;',
        )

    def test_enter_prevents_default_and_sends_only_when_idle(self):
        self.assertRegex(
            self.script,
            r'if\s*\(\s*e\.key\s*===\s*"Enter"\s*\)\s*\{\s*'
            r'e\.preventDefault\(\);\s*if\s*\(\s*!isGenerating\s*\)\s*sendMessage\(\);',
        )


if __name__ == "__main__":
    unittest.main()
