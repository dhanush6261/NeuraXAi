"""Safe, bounded extraction for Task 33/34 uploaded documents."""

from pathlib import Path

from core.tokens import estimate_tokens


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
