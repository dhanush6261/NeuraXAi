"""Task 36 cleaning tests."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock
import zipfile

from openpyxl import Workbook, load_workbook

import app as app_module
from core import config, memory
from core.files import save_upload
from tools.cleaning import clean_file


class CleaningTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = mock.patch.object(config, "DATA_DIR", str(Path(self.temp.name) / "data"))
        patcher.start()
        self.addCleanup(patcher.stop)
        memory_patcher = mock.patch.object(memory, "MEMORY_FILE", str(Path(self.temp.name) / "memory.json"))
        memory_patcher.start()
        self.addCleanup(memory_patcher.stop)
        self.client = app_module.app.test_client()

    def test_csv_cleaning_keeps_expected_rows_and_original_bytes(self):
        source, output = Path(self.temp.name) / "dirty.csv", Path(self.temp.name) / "clean.csv"
        source.write_text("name,age\nRamu,20\n\nRamu,20\nDhanush,21\n", encoding="utf-8")
        before = source.read_bytes()
        report = clean_file(source, output)
        self.assertEqual(output.read_text(encoding="utf-8"), "name,age\nRamu,20\nDhanush,21\n")
        self.assertEqual(report["empty_rows_removed"], 1)
        self.assertEqual(report["duplicate_rows_removed"], 1)
        self.assertEqual(source.read_bytes(), before)

    def test_xlsx_cleaning_keeps_expected_rows_and_original_bytes(self):
        source, output = Path(self.temp.name) / "dirty.xlsx", Path(self.temp.name) / "clean.xlsx"
        book = Workbook()
        book.active.title = "Data"
        for row in (("name", "age"), ("Ramu", 20), (None, None), ("Ramu", 20), ("Dhanush", 21)):
            book.active.append(row)
        book.save(source)
        before = source.read_bytes()
        report = clean_file(source, output)
        cleaned_wb = load_workbook(output)
        self.assertEqual(list(cleaned_wb["Data"].values), [("name", "age"), ("Ramu", 20), ("Dhanush", 21)])
        self.assertGreaterEqual(cleaned_wb["Data"].column_dimensions["A"].width, 12)
        self.assertEqual(report["output_rows"], 3)
        self.assertEqual(source.read_bytes(), before)

    def test_route_creates_downloadable_cleaned_copy(self):
        original = b"x\n1\n1\n\n"
        save_upload("items.csv", original)
        response = self.client.post("/clean", json={"upload": "items.csv"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["filename"], "items-cleaned.csv")
        download = self.client.get("/outputs/items-cleaned.csv")
        self.assertEqual(download.status_code, 200)
        download.close()
        self.assertEqual((Path(config.DATA_DIR) / "uploads" / "items.csv").read_bytes(), original)

    def test_cleaning_result_is_saved_in_its_own_session(self):
        save_upload("items.csv", b"x\n1\n1\n")
        response = self.client.post("/clean", json={"upload": "items.csv", "create_chat": True, "memory": True})
        self.assertEqual(response.status_code, 200)
        session_id = response.get_json()["session_id"]
        messages = self.client.get(f"/sessions/{session_id}/messages").get_json()["messages"]
        self.assertEqual(len(messages), 1)
        self.assertIn(response.get_json()["filename"], messages[0]["content"])
        self.assertIn('"duplicate_rows_removed": 1', messages[0]["content"])
        self.assertEqual(self.client.get(f"/sessions/{session_id}/messages").get_json()["messages"], messages)
        sessions = self.client.get("/sessions").get_json()["sessions"]
        self.assertEqual(next(item["title"] for item in sessions if item["id"] == session_id), "Cleaned: items.csv")

    def test_new_chat_outputs_do_not_overwrite_previous_downloads(self):
        save_upload("items.csv", b"x\n1\n1\n")
        first = self.client.post("/clean", json={"upload": "items.csv", "create_chat": True, "memory": True}).get_json()
        second_upload = save_upload("items.csv", b"x\n2\n2\n")
        second = self.client.post("/clean", json={"upload": second_upload, "create_chat": True, "memory": True}).get_json()
        self.assertNotEqual(first["filename"], second["filename"])
        first_download = self.client.get("/outputs/" + first["filename"])
        self.assertEqual(first_download.data, b"x\r\n1\r\n")
        first_download.close()

    def test_recleaning_generated_filename_stays_short_and_distinct(self):
        name = "items-cleaned-" + "a" * 32 + "-cleaned-" + "b" * 32 + ".csv"
        save_upload(name, b"x\n1\n")
        result = self.client.post("/clean", json={"upload": name, "create_chat": True, "memory": True}).get_json()
        self.assertRegex(result["filename"], r"^items-cleaned-[0-9a-f]{32}\.csv$")

    def test_oversized_uncompressed_xlsx_is_rejected_by_clean_file(self):
        bomb = Path(self.temp.name) / "bomb.xlsx"
        output = Path(self.temp.name) / "clean.xlsx"
        with zipfile.ZipFile(bomb, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("xl/sheet1.xml", b"B" * 4096)
        with mock.patch.object(config, "MAX_ARCHIVE_UNCOMPRESSED_BYTES", 1024):
            with self.assertRaisesRegex(ValueError, "uncompressed size exceeds"):
                clean_file(bomb, output)
        self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
