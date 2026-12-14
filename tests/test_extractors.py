"""Task 34 extraction coverage with sample PDF, XLSX and DOCX files."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock
import zipfile

from docx import Document
from openpyxl import Workbook
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from core import config
from tools.extractors import extract_document


class DocumentExtractorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)

    def make_text_pdf(self, path, text):
        writer = PdfWriter()
        page = writer.add_blank_page(width=200, height=200)
        font = writer._add_object(DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }))
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
        })
        content = DecodedStreamObject()
        content.set_data(f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET".encode("ascii"))
        page[NameObject("/Contents")] = writer._add_object(content)
        with path.open("wb") as stream:
            writer.write(stream)

    def test_sample_pdf_xlsx_and_docx_extract_expected_text(self):
        pdf = self.folder / "sample.pdf"
        self.make_text_pdf(pdf, "PDF fixture text")
        xlsx = self.folder / "sample.xlsx"
        workbook = Workbook()
        workbook.active.title = "Summary"
        workbook.active.append(["Name", "Dhanush"])
        workbook.save(xlsx)
        docx = self.folder / "sample.docx"
        document = Document()
        document.add_paragraph("DOCX fixture text")
        document.save(docx)
        self.assertEqual(extract_document(pdf), "PDF fixture text")
        self.assertIn("Name | Dhanush", extract_document(xlsx))
        self.assertEqual(extract_document(docx), "DOCX fixture text")

    def test_scanned_and_encrypted_pdf_have_clear_messages(self):
        scanned = self.folder / "scanned.pdf"
        writer = PdfWriter()
        writer.add_blank_page(width=72, height=72)
        with scanned.open("wb") as stream:
            writer.write(stream)
        with self.assertRaisesRegex(ValueError, r"no text found \(scanned\? OCR comes in Stage 16\)"):
            extract_document(scanned)

        encrypted = self.folder / "encrypted.pdf"
        writer = PdfWriter()
        writer.add_blank_page(width=72, height=72)
        writer.encrypt("secret")
        with encrypted.open("wb") as stream:
            writer.write(stream)
        with self.assertRaisesRegex(ValueError, "encrypted PDF"):
            extract_document(encrypted)

    def test_corrupt_documents_return_a_clear_error(self):
        corrupt = self.folder / "broken.docx"
        corrupt.write_bytes(b"not a document")
        with self.assertRaisesRegex(ValueError, "could not extract DOCX text"):
            extract_document(corrupt)

    def test_oversized_uncompressed_xlsx_is_rejected_before_parsing(self):
        bomb = self.folder / "bomb.xlsx"
        with zipfile.ZipFile(bomb, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("xl/sharedStrings.xml", b"A" * 4096)
        with mock.patch.object(config, "MAX_ARCHIVE_UNCOMPRESSED_BYTES", 1024):
            with self.assertRaisesRegex(ValueError, "uncompressed size exceeds"):
                extract_document(bomb)

    def test_excessive_archive_entries_docx_is_rejected_before_parsing(self):
        many = self.folder / "many.docx"
        with zipfile.ZipFile(many, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for index in range(10):
                archive.writestr(f"word/part_{index}.xml", b"<p/>")
        with mock.patch.object(config, "MAX_ARCHIVE_ENTRIES", 5):
            with self.assertRaisesRegex(ValueError, "maximum allowed entries"):
                extract_document(many)


if __name__ == "__main__":
    unittest.main()
