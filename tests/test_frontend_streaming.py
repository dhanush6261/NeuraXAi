"""Static regression checks for critical browser streaming behavior."""
import unittest
from pathlib import Path


APP_JS = Path(__file__).resolve().parents[1] / "web" / "static" / "app.js"


class TestFrontendStreamingContract(unittest.TestCase):
    def test_decoder_flushes_trailing_utf8_bytes_at_stream_end(self):
        source = APP_JS.read_text(encoding="utf-8")
        self.assertIn("const trailingText = decoder.decode();", source)
        self.assertIn("if (trailingText) {", source)


if __name__ == "__main__":
    unittest.main()
