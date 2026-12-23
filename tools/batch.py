"""Bounded batch document processor for Stage 16 freelancing workflows."""

from core import files
from safety import kill_switch
from tools.cleaning import clean_file
from tools.invoice import extract_invoice_from_upload

MAX_BATCH_FILES = 20
ALLOWED_BATCH_ACTIONS = frozenset({"extract", "clean", "invoice"})


def run_batch(uploads: list[str], action: str = "extract") -> dict:
    """Process a bounded list of uploaded filenames and return per-file results."""
    if kill_switch.is_killed():
        raise PermissionError("emergency stop is active")
    if action not in ALLOWED_BATCH_ACTIONS:
        raise ValueError("action must be extract, clean, or invoice")
    if not isinstance(uploads, list) or not uploads:
        raise ValueError("uploads must be a non-empty list of filenames")
    if len(uploads) > MAX_BATCH_FILES:
        raise ValueError(f"batch exceeds max {MAX_BATCH_FILES} files")

    results = []
    succeeded = 0
    for item in uploads:
        if kill_switch.is_killed():
            results.append({"upload": str(item), "ok": False, "error": "emergency stop is active"})
            continue
        if not isinstance(item, str) or not item.strip():
            results.append({"upload": str(item), "ok": False, "error": "invalid filename"})
            continue
        name = item.strip()
        try:
            if action == "extract":
                text = files.extract_full_upload(name)
                results.append({"upload": name, "ok": True, "chars": len(text)})
            elif action == "clean":
                src = files.upload_path(name)
                dest_dir = files.outputs_dir()
                cleaned_path, report = clean_file(src, dest_dir)
                results.append({"upload": name, "ok": True, "output_filename": cleaned_path.name, "report": report})
            else:
                inv = extract_invoice_from_upload(name)
                results.append({"upload": name, "ok": True, "output_filename": inv["output_filename"]})
            succeeded += 1
        except (ValueError, FileNotFoundError, OSError) as exc:
            results.append({"upload": name, "ok": False, "error": str(exc)})

    return {
        "action": action,
        "total": len(uploads),
        "succeeded": succeeded,
        "failed": len(uploads) - succeeded,
        "results": results,
    }
