"""Extract PDF tables and create one safe XLSX worksheet per table."""

from openpyxl import Workbook
import pdfplumber


def extract_pdf_tables(path):
    """Return tables from *path*, normalising PDF null cells to blank strings."""
    try:
        with pdfplumber.open(str(path)) as document:
            tables = []
            for page in document.pages:
                for table in page.extract_tables():
                    rows = [["" if cell is None else str(cell) for cell in row] for row in table]
                    if rows:
                        tables.append(rows)
            return tables
    except Exception as error:
        raise ValueError(f"could not extract PDF tables: {error}") from error


def write_tables_xlsx(tables, destination):
    """Write non-empty *tables* to *destination*, one sheet per table."""
    if not tables:
        raise ValueError("no tables to write")
    workbook = Workbook()
    workbook.remove(workbook.active)
    for number, table in enumerate(tables, start=1):
        sheet = workbook.create_sheet(title=f"Table {number}")
        for row in table:
            sheet.append(row)
    workbook.save(destination)
