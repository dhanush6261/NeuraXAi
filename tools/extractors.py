"""Safe, bounded extraction for Task 33/34 uploaded documents."""

from pathlib import Path
import zipfile

from core import config
from core.tokens import estimate_tokens


def validate_zip_archive(path, *, max_uncompressed_bytes=None, max_entries=None):
    """Reject zip-based Office archives whose uncompressed size or entry count exceeds limits."""
    size_limit = config.MAX_ARCHIVE_UNCOMPRESSED_BYTES if max_uncompressed_bytes is None else max_uncompressed_bytes
    entry_limit = config.MAX_ARCHIVE_ENTRIES if max_entries is None else max_entries
    with zipfile.ZipFile(path, "r") as archive:
        infos = archive.infolist()
        if len(infos) > entry_limit:
            raise ValueError(f"archive exceeds maximum allowed entries ({entry_limit})")
        total_size = 0
        for info in infos:
            if info.file_size < 0:
                raise ValueError("archive contains invalid entry size")
            total_size += info.file_size
            if total_size > size_limit:
                raise ValueError(f"archive uncompressed size exceeds {size_limit} bytes")


def cap_text(text, max_tokens):
    """Return UTF-8 text clipped to an estimated-token budget."""
    if estimate_tokens(text) <= max_tokens:
        return text
    low, high = 0, len(text)
    while low < high:
        middle = (low + high + 1) // 2
        if estimate_tokens(text[:middle]) <= max_tokens:
            low = middle
        else:
            high = middle - 1
    return text[:low]


def extract_document(path):
    """Extract readable text from one supported upload without OCR or macros."""
    source = Path(path)
    suffix = source.suffix.lower()
    try:
        if suffix == ".pdf":
            return _extract_pdf(source)
        if suffix == ".xlsx":
            return _extract_xlsx(source)
        if suffix == ".docx":
            return _extract_docx(source)
    except ValueError:
        raise
    except Exception as error:
        raise ValueError(f"could not extract {suffix[1:].upper()} text (file may be corrupt)") from error
    raise ValueError("unsupported file type")


def _extract_pdf(path):
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    if reader.is_encrypted:
        raise ValueError("encrypted PDF cannot be extracted")
    text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    if not text:
        raise ValueError("no text found (scanned? OCR comes in Stage 16)")
    return text


def _extract_xlsx(path):
    from openpyxl import load_workbook

    validate_zip_archive(path)
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        lines = []
        for sheet in workbook.worksheets:
            lines.append(f"[Sheet: {sheet.title}]")
            for row in sheet.iter_rows(values_only=True):
                values = [str(value) for value in row if value is not None]
                if values:
                    lines.append(" | ".join(values))
        text = "\n".join(lines).strip()
        if not text or all(line.startswith("[Sheet:") for line in lines):
            raise ValueError("no text found in spreadsheet")
        return text
    finally:
        workbook.close()


def _extract_docx(path):
    from docx import Document

    validate_zip_archive(path)
    document = Document(str(path))
    lines = [paragraph.text.strip() for paragraph in document.paragraphs if paragraph.text.strip()]
    for table in document.tables:
        for row in table.rows:
            values = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if values:
                lines.append(" | ".join(values))
    text = "\n".join(lines).strip()
    if not text:
        raise ValueError("no text found in document")
    return text
