"""Safe CSV and XLSX row cleaning for Task 36."""

import csv

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from tools.extractors import validate_zip_archive


def _is_empty(row):
    return not row or all(value is None or (isinstance(value, str) and not value.strip()) for value in row)


def clean_rows(rows, columns=None):
    """Drop empty and duplicate rows, optionally comparing selected zero-based columns."""
    if columns is not None and (not isinstance(columns, list) or not all(isinstance(column, int) and column >= 0 for column in columns)):
        raise ValueError("columns must be a list of non-negative column indexes")
    cleaned, seen, empty, duplicates = [], set(), 0, 0
    for row in rows:
        row = list(row)
        if _is_empty(row):
            empty += 1
            continue
        key = tuple(row[index] if index < len(row) else None for index in columns) if columns is not None else tuple(row)
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        cleaned.append(row)
    return cleaned, {"input_rows": len(rows), "output_rows": len(cleaned), "empty_rows_removed": empty, "duplicate_rows_removed": duplicates}


def clean_file(source, destination, columns=None):
    """Create a cleaned copy while leaving the source file unchanged."""
    suffix = source.suffix.lower()
    if suffix == ".csv":
        with source.open("r", encoding="utf-8-sig", newline="") as file:
            rows = list(csv.reader(file))
        cleaned, report = clean_rows(rows, columns)
        with destination.open("w", encoding="utf-8", newline="") as file:
            csv.writer(file).writerows(cleaned)
        return {"sheets": [{"sheet": "CSV", **report}], **report}
    if suffix != ".xlsx":
        raise ValueError("choose a CSV or XLSX upload to clean")
    validate_zip_archive(source)
    workbook = load_workbook(source)
    reports = []
    totals = {"input_rows": 0, "output_rows": 0, "empty_rows_removed": 0, "duplicate_rows_removed": 0}
    for sheet in workbook.worksheets:
        rows = list(sheet.iter_rows(values_only=True))
        cleaned, report = clean_rows(rows, columns)
        sheet.delete_rows(1, sheet.max_row)
        for row in cleaned:
            sheet.append(row)
        max_cols = max((len(row) for row in cleaned), default=0)
        for col_index in range(1, max_cols + 1):
            longest_line = max(
                (
                    len(line)
                    for row in cleaned
                    if col_index - 1 < len(row)
                    for line in str(row[col_index - 1] or "").split("\n")
                ),
                default=0,
            )
            sheet.column_dimensions[get_column_letter(col_index)].width = min(45, max(12, longest_line + 3))
        reports.append({"sheet": sheet.title, **report})
        for key in totals:
            totals[key] += report[key]
    workbook.save(destination)
    return {"sheets": reports, **totals}
