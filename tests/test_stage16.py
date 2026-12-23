"""Tests for Stage 16 OCR adapter, structured invoice extraction, and batch processing."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from openpyxl import load_workbook

import app as neurax_app
from core import config, files
from safety import kill_switch
from tools.invoice import parse_invoice_fields
from tools.ocr import OCRUnavailableError, ocr_image_file

_SAMPLE_INVOICE = """
Vendor: Acme Supplies Ltd
Invoice Number: INV-2026-042
Date: 2026-12-23

Wireless Mouse      2   $40.00
USB-C Hub           1   $35.00

Subtotal: $75.00
Tax: $13.50
Total: $88.50
"""


class Stage16Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._data_patch = patch.object(config, "DATA_DIR", self.tmp.name)
        self._data_patch.start()
        kill_switch.reset()
        self.client = neurax_app.app.test_client()

    def tearDown(self):
        kill_switch.reset()
        self._data_patch.stop()
        self.tmp.cleanup()

    def test_ocr_image_file_validation_and_mocked_tesseract(self):
        img = Path(self.tmp.name) / "scan.png"
        img.write_bytes(b"\x89PNG\r\n\x1a\n")
        bad = Path(self.tmp.name) / "bad.exe"
        bad.write_bytes(b"MZ")

        with self.assertRaises(ValueError):
            ocr_image_file(bad)

        with patch("tools.ocr.shutil.which", return_value=None):
            with self.assertRaises(OCRUnavailableError):
                ocr_image_file(img)

        proc = MagicMock(returncode=0, stdout="Extracted OCR text", stderr="")
        with (
            patch("tools.ocr.shutil.which", return_value="tesseract"),
            patch("tools.ocr.subprocess.run", return_value=proc) as run_mock,
        ):
            self.assertEqual(ocr_image_file(img, language="telugu"), "Extracted OCR text")
            self.assertIn("eng+tel", run_mock.call_args.args[0])

    def test_parse_invoice_fields_extracts_header_and_items(self):
        parsed = parse_invoice_fields(_SAMPLE_INVOICE)
        self.assertEqual(parsed["invoice_number"], "INV-2026-042")
        self.assertEqual(parsed["date"], "2026-12-23")
        self.assertEqual(parsed["vendor"], "Acme Supplies Ltd")
        self.assertEqual(parsed["total"], "$88.50")
        self.assertEqual(len(parsed["line_items"]), 2)
        self.assertEqual(parsed["line_items"][0]["qty"], 2)

    def test_invoice_extract_route_creates_downloadable_xlsx(self):
        saved = files.save_upload("invoice.txt", _SAMPLE_INVOICE.encode("utf-8"))
        resp = self.client.post("/invoice/extract", json={"upload": saved})
        self.assertEqual(resp.status_code, 200)
        payload = resp.get_json()
        self.assertEqual(payload["invoice"]["invoice_number"], "INV-2026-042")

        out_path = files.output_path(payload["output_filename"])
        wb = load_workbook(out_path)
        self.assertEqual(wb.sheetnames, ["Summary", "Line Items"])
        self.assertEqual(wb["Line Items"]["A2"].value, "Wireless Mouse")
        wb.close()

    def test_batch_process_route_handles_partial_failures_and_limits(self):
        f1 = files.save_upload("a.txt", b"hello batch")
        resp = self.client.post(
            "/batch/process",
            json={"uploads": [f1, "missing.txt"], "action": "extract"},
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.get_json()
        self.assertEqual(body["total"], 2)
        self.assertEqual(body["succeeded"], 1)
        self.assertEqual(body["failed"], 1)

        too_many = self.client.post(
            "/batch/process",
            json={"uploads": ["a.txt"] * 25, "action": "extract"},
        )
        self.assertEqual(too_many.status_code, 400)


if __name__ == "__main__":
    unittest.main()
