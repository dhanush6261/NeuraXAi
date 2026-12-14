"""Task 35: PDF-table conversion and generated-download coverage."""

import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from openpyxl import load_workbook
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

import app as app_module
from core import config, memory
from core.files import save_upload
from tools.pdf_tables import extract_pdf_tables, write_tables_xlsx


class PdfTablesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.data_dir = self.folder / "data"
        patcher = mock.patch.object(config, "DATA_DIR", str(self.data_dir))
        patcher.start()
        self.addCleanup(patcher.stop)
        memory_patch = mock.patch.object(memory, "MEMORY_FILE", str(self.folder / "memory.json"))
        memory_patch.start()
        self.addCleanup(memory_patch.stop)
        self.client = app_module.app.test_client()

    def make_two_table_pdf(self, path):
        """Build a small ruled-table fixture without a separate PDF dependency."""
        writer = PdfWriter()
        page = writer.add_blank_page(width=300, height=300)
        font = writer._add_object(DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }))
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
        })
        commands = ["0.7 w"]
        for left, bottom, cells in ((30, 190, (("Item", "Cost"), ("Pen", "10"))),
                                    (30, 100, (("City", "Code"), ("Hyderabad", "500001")))):
            right, top, middle = left + 220, bottom + 60, left + 110
            for y in (bottom, bottom + 30, top):
                commands.append(f"{left} {y} m {right} {y} l S")
            for x in (left, middle, right):
                commands.append(f"{x} {bottom} m {x} {top} l S")
            for row_number, row in enumerate(cells):
                y = top - 20 - row_number * 30
                for column, value in enumerate(row):
                    x = left + 10 + column * 110
                    commands.append(f"BT /F1 10 Tf {x} {y} Td ({value}) Tj ET")
        content = DecodedStreamObject()
        content.set_data("\n".join(commands).encode("ascii"))
        page[NameObject("/Contents")] = writer._add_object(content)
        with path.open("wb") as stream:
            writer.write(stream)

    def test_two_table_fixture_generates_matching_xlsx_sheets(self):
        pdf = self.folder / "two-tables.pdf"
        output = self.folder / "two-tables.xlsx"
        self.make_two_table_pdf(pdf)

        tables = extract_pdf_tables(pdf)
        self.assertEqual(tables, [
            [["Item", "Cost"], ["Pen", "10"]],
            [["City", "Code"], ["Hyderabad", "500001"]],
        ])
        write_tables_xlsx(tables, output)

        workbook = load_workbook(output, data_only=True)
        self.assertEqual(workbook.sheetnames, ["Table 1", "Table 2"])
        self.assertEqual(list(workbook["Table 1"].values), [("Item", "Cost"), ("Pen", "10")])
        self.assertEqual(list(workbook["Table 2"].values), [("City", "Code"), ("Hyderabad", "500001")])

    def test_output_column_widths_and_multiline_rows(self):
        output = self.folder / "formatted.xlsx"
        write_tables_xlsx([[['Code', 'Description'], ['00123', 'Wireless mouse'],
                            ['00456', 'Keyboard with\nnumber pad'], ['00789', 'Long text ' * 12]]], output)
        sheet = load_workbook(output).active
        self.assertEqual(sheet['A2'].value, '00123')
        self.assertEqual(sheet['B2'].value, 'Wireless mouse')
        self.assertGreaterEqual(sheet.column_dimensions['B'].width, len('Wireless mouse') + 2)
        self.assertLessEqual(sheet.column_dimensions['B'].width, 45)
        self.assertTrue(sheet['B3'].alignment.wrap_text)
        self.assertGreaterEqual(sheet.row_dimensions[3].height, 30)
        self.assertGreater(sheet.row_dimensions[4].height, 15)

    def test_pdf_with_no_tables_has_no_output_file(self):
        blank = self.folder / "blank.pdf"
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        with blank.open("wb") as stream:
            writer.write(stream)
        self.assertEqual(extract_pdf_tables(blank), [])

    def test_conversion_download_and_delete_stay_in_outputs_folder(self):
        pdf = self.folder / "invoice.pdf"
        self.make_two_table_pdf(pdf)
        save_upload("invoice.pdf", pdf.read_bytes())

        response = self.client.post("/pdf-tables", json={"upload": "invoice.pdf"})
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["tables"], [{"sheet": "Table 1", "rows": 2}, {"sheet": "Table 2", "rows": 2}])
        self.assertEqual(payload["filename"], "invoice-tables.xlsx")
        self.assertEqual(self.client.get("/outputs").get_json(), {"outputs": ["invoice-tables.xlsx"]})
        download = self.client.get("/outputs/invoice-tables.xlsx")
        self.assertEqual(download.status_code, 200)
        self.assertIn("attachment", download.headers["Content-Disposition"])
        download.close()
        self.assertEqual(self.client.delete("/outputs/invoice-tables.xlsx").status_code, 204)
        self.assertEqual(self.client.get("/outputs/invoice-tables.xlsx").status_code, 404)

    def test_chat_conversion_preserves_download_and_respects_memory(self):
        pdf = self.folder / "invoice.pdf"
        self.make_two_table_pdf(pdf)
        with pdf.open("rb") as stream:
            upload = self.client.post("/upload", data={"file": (stream, "invoice.pdf")})
        filename = upload.get_json()["name"]
        outputs = []
        for remember in (True, False):
            result = self.client.post("/pdf-tables", json={
                "upload": filename, "create_chat": True, "memory": remember
            }).get_json()
            messages = self.client.get(f"/sessions/{result['session_id']}/messages").get_json()["messages"]
            if remember:
                self.assertTrue(messages[0]["content"].startswith("[pdf-tables]"))
                self.assertIn(result["filename"], messages[0]["content"])
            else:
                self.assertEqual(messages, [])
            outputs.append(result["filename"])
        self.assertNotEqual(*outputs)
        with self.client.get("/outputs/" + outputs[0]) as download:
            workbook = load_workbook(io.BytesIO(download.data))
            self.assertEqual(workbook.sheetnames, ["Table 1", "Table 2"])

    def test_route_reports_no_tables_and_rejects_non_pdf_or_paths(self):
        blank = self.folder / "blank.pdf"
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        with blank.open("wb") as stream:
            writer.write(stream)
        save_upload("blank.pdf", blank.read_bytes())
        save_upload("notes.txt", b"not a PDF")

        response = self.client.post("/pdf-tables", json={"upload": "blank.pdf"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"message": "No tables found in this PDF.", "tables": []})
        self.assertEqual(self.client.get("/outputs").get_json(), {"outputs": []})
        self.assertEqual(self.client.post("/pdf-tables", json={"upload": "notes.txt"}).status_code, 400)
        self.assertEqual(self.client.get("/outputs/../audit.jsonl").status_code, 400)

    def test_frontend_exposes_conversion_download_and_deletion_contract(self):
        source = (Path(__file__).parents[1] / "web" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn("Convert PDF tables to Excel", source)
        self.assertIn('requestJSON("/pdf-tables"', source)
        self.assertIn("/outputs/${encodeURIComponent(result.filename)}", source)
        self.assertIn("Delete Excel file", source)


if __name__ == "__main__":
    unittest.main()
