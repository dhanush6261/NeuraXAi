"""Regression checks for frontend cancellation lifecycle behavior."""

from pathlib import Path
import unittest


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "web" / "static" / "app.js"


class FrontendCancellationLifecycleContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = SCRIPT_PATH.read_text(encoding="utf-8")

    def test_abort_shows_a_non_error_stopped_note(self):
        self.assertRegex(
            self.script,
            r'if\s*\(\s*err\.name\s*===\s*"AbortError"\s*\)\s*\{',
        )
        self.assertIn('note.className = "stopped-note";', self.script)
        self.assertIn('note.textContent = "Generation stopped";', self.script)

    def test_only_the_active_request_resets_generation_state(self):
        self.assertRegex(
            self.script,
            r'if\s*\(\s*controller\s*===\s*myController\s*\)\s*\{\s*'
            r'controller\s*=\s*null;\s*isGenerating\s*=\s*false;\s*'
            r'setButtonState\(\s*"send"\s*\);',
        )


if __name__ == "__main__":
    unittest.main()
