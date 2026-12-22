"""Regression checks for frontend memory-toggle persistence."""

from pathlib import Path
import unittest


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "web" / "static" / "app.js"


class FrontendMemoryToggleContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = SCRIPT_PATH.read_text(encoding="utf-8")

    def test_toggle_defaults_to_enabled_unless_explicitly_disabled(self):
        self.assertIn('const memoryKey = "neuraxai.memory";', self.script)
        self.assertRegex(
            self.script,
            r'memoryToggle\.checked\s*=\s*localStorage\.getItem\(memoryKey\)\s*!==\s*"false"',
        )

    def test_toggle_change_persists_the_current_checkbox_state(self):
        self.assertRegex(
            self.script,
            r'memoryToggle\.addEventListener\(\s*"change"\s*,\s*\(\)\s*=>\s*\{',
        )
        self.assertRegex(
            self.script,
            r'localStorage\.setItem\(memoryKey,\s*String\(memoryToggle\.checked\)\)',
        )


if __name__ == "__main__":
    unittest.main()
