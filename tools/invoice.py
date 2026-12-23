"""Structured invoice field extraction and XLSX export for Stage 16 workflows."""

from pathlib import Path
import re
import uuid

from openpyxl import Workbook

from core import files


def parse_invoice_fields(text: str) -> dict:
    """Extract common invoice header fields and line items from plain text."""
    if not isinstance(text, str):
        raise ValueError("invoice text must be a string")

    def _find(pattern: str) -> str:
        match = re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
        return match.group(1).strip() if match else ""

    invoice_number = _find(r"invoice\s*(?:no\.?|number|#)\s*[:\-]?\s*([A-Z0-9\-\/]+)")
    date = _find(r"(?:invoice\s*)?date\s*[:\-]?\s*([0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{2}[\/\-][0-9]{2}[\/\-][0-9]{2,4})")
    vendor = _find(r"(?:vendor|from|supplier)\s*[:\-]\s*([^\r\n]+)")
    subtotal = _find(r"subtotal\s*[:\-]?\s*([\$₹€£]?\s*[0-9,]+(?:\.[0-9]{1,2})?)")
    tax = _find(r"(?:tax|gst|vat)\s*[:\-]?\s*([\$₹€£]?\s*[0-9,]+(?:\.[0-9]{1,2})?)")
    total = _find(r"(?:^|\b)(?:grand\s*)?total\s*[:\-]?\s*([\$₹€£]?\s*[0-9,]+(?:\.[0-9]{1,2})?)")

    line_items = []
    for line in text.splitlines():
        item_match = re.match(
            r"^\s*([A-Za-z0-9][A-Za-z0-9 \-\/]{1,60}?)\s{2,}(\d+)\s+([\$₹€£]?[0-9,]+(?:\.[0-9]{1,2})?)\s*$",
            line,
        )
        if item_match:
            line_items.append(
                {
                    "item": item_match.group(1).strip(),
                    "qty": int(item_match.group(2)),
                    "amount": item_match.group(3).strip(),
                }
            )

    return {
        "invoice_number": invoice_number,
        "date": date,
        "vendor": vendor,
        "subtotal": subtotal,
        "tax": tax,
        "total": total,
        "line_items": line_items,
    }


def export_invoice_xlsx(invoice: dict, destination: Path) -> Path:
    """Write structured invoice summary and line items to a formatted XLSX workbook."""
    wb = Workbook()
    ws_summary = wb.active
    ws_summary.title = "Summary"
    ws_summary.append(["Field", "Value"])
    for key in ("invoice_number", "date", "vendor", "subtotal", "tax", "total"):
        ws_summary.append([key, invoice.get(key, "")])

    ws_items = wb.create_sheet(title="Line Items")
    ws_items.append(["Item", "Qty", "Amount"])
    for row in invoice.get("line_items") or []:
        ws_items.append([row.get("item", ""), row.get("qty", ""), row.get("amount", "")])

    for sheet in (ws_summary, ws_items):
        for col in sheet.columns:
            max_len = max((len(str(cell.value or "")) for cell in col), default=8)
            sheet.column_dimensions[col[0].column_letter].width = min(max(max_len + 4, 12), 48)

    destination.parent.mkdir(parents=True, exist_ok=True)
    wb.save(destination)
    return destination


def extract_invoice_from_upload(filename: str) -> dict:
    """Extract invoice fields from an uploaded file and save a downloadable XLSX copy."""
    src = files.upload_path(filename)
    text = files.extract_full_upload(src.name)
    invoice = parse_invoice_fields(text)
    stem = Path(src.name).stem[:32]
    out_name = f"{stem}-invoice-{uuid.uuid4().hex[:8]}.xlsx"
    dest = files.output_path(out_name)
    export_invoice_xlsx(invoice, dest)
    return {"invoice": invoice, "output_filename": dest.name}
