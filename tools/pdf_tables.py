"""Extract PDF tables and create one safe XLSX worksheet per table."""

from openpyxl import Workbook
from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter
import pdfplumber
import textwrap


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
        for column in sheet.columns:
            longest_line = max(
                (len(line) for cell in column for line in str(cell.value or "").split("\n")),
                default=0,
            )
            sheet.column_dimensions[get_column_letter(column[0].column)].width = min(45, max(12, longest_line + 3))
        for row in sheet.iter_rows():
            lines = 1
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=True)
                width = int(sheet.column_dimensions[get_column_letter(cell.column)].width) - 3
                line_count = sum(max(1, len(textwrap.wrap(line, width=width))) for line in str(cell.value or "").split("\n"))
                lines = max(lines, line_count)
            if lines > 1:
                sheet.row_dimensions[row[0].row].height = 15 * lines
    workbook.save(destination)
