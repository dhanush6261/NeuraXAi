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

    def test_sidebar_file_tools_bubble_and_dropdown_contract(self):
        root = Path(__file__).resolve().parents[1]
        page = (root / "web" / "templates" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn('class="file-tools-pill"', page)
        self.assertIn('id="file-tools-toggle"', page)
        self.assertIn('id="file-tools-menu"', page)
        self.assertIn('data-file-action="pdf"', page)
        self.assertIn('data-file-action="clean"', page)
        self.assertIn('data-file-action="upload"', page)
        self.assertIn('id="clean-picker"', page)
        self.assertIn('id="upload-label"', page)
        self.assertIn('setFileToolsMenuOpen', script)
        self.assertIn('Change ${ext} file', script)


if __name__ == "__main__":
    unittest.main()
