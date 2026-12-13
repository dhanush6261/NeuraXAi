"""Task 33 browser upload contract."""

from pathlib import Path
import unittest


class FrontendUploadContractTests(unittest.TestCase):
    def test_upload_control_and_remove_request_are_present(self):
        root = Path(__file__).resolve().parents[1]
        page = (root / "web" / "templates" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="upload-input"', page)
        self.assertIn('accept=".csv,.txt,.pdf,.xlsx,.docx,', page)
        self.assertIn('requestJSON("/upload", { method: "POST", body: form })', script)
        self.assertIn('method: "DELETE"', script)
        self.assertIn('upload: selectedUpload', script)


if __name__ == "__main__":
    unittest.main()
