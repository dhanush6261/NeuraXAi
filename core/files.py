"""Private upload storage and text extraction for Task 33."""

import re
import uuid
from pathlib import Path

from core import config
from safety.paths import UnsafePath, allowed_path
from tools.extractors import cap_text, extract_document


ALLOWED_UPLOAD_SUFFIXES = {".csv", ".txt", ".pdf", ".xlsx", ".docx"}
ALLOWED_OUTPUT_SUFFIXES = {".csv", ".xlsx"}


def uploads_dir():
    folder = Path(config.DATA_DIR) / "uploads"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def outputs_dir():
    """Return the private folder used for generated, downloadable files."""
    folder = Path(config.DATA_DIR) / "outputs"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def sanitize_upload_name(filename):
    """Reject paths, then return a conservative display/storage filename."""
    if not isinstance(filename, str) or not filename or "/" in filename or "\\" in filename:
        raise ValueError("filename must not contain a path")
    if filename in {".", ".."} or ".." in Path(filename).parts:
        raise ValueError("filename must not contain parent traversal")
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", filename).strip(" .")
    if not cleaned or Path(cleaned).suffix.lower() not in ALLOWED_UPLOAD_SUFFIXES:
        raise ValueError("only .csv, .txt, .pdf, .xlsx and .docx files are allowed")
    return cleaned


def upload_path(filename):
    name = sanitize_upload_name(filename)
    try:
        return allowed_path(uploads_dir() / name, [uploads_dir()])
    except UnsafePath as error:
        raise ValueError(str(error)) from error


def sanitize_output_name(filename):
    """Validate a generated-file name before it is served or deleted."""
    if not isinstance(filename, str) or not filename or "/" in filename or "\\" in filename:
        raise ValueError("filename must not contain a path")
    if filename in {".", ".."} or ".." in Path(filename).parts:
        raise ValueError("filename must not contain parent traversal")
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", filename).strip(" .")
    if not cleaned or Path(cleaned).suffix.lower() not in ALLOWED_OUTPUT_SUFFIXES:
        raise ValueError("only generated .csv and .xlsx files are available")
    return cleaned


def output_path(filename):
    name = sanitize_output_name(filename)
    try:
        return allowed_path(outputs_dir() / name, [outputs_dir()])
    except UnsafePath as error:
        raise ValueError(str(error)) from error


def save_upload(filename, content):
    if not isinstance(content, bytes) or not content:
        raise ValueError("file must not be empty")
    if len(content) > config.MAX_UPLOAD_BYTES:
        raise ValueError(f"file must not exceed {config.MAX_UPLOAD_BYTES} bytes")
    path = upload_path(filename)
    if path.suffix.lower() in {".csv", ".txt"}:
        try:
            content.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError("file must be valid UTF-8 text") from error
    while True:
        try:
            stream = path.open("xb")
        except FileExistsError:
            original = Path(sanitize_upload_name(filename))
            name = f"{original.stem[:180]}-{uuid.uuid4().hex}{original.suffix}"
            path = upload_path(name)
            continue
        try:
            with stream:
                stream.write(content)
        except OSError:
            path.unlink(missing_ok=True)
            raise
        return path.name


def list_uploads():
    folder = uploads_dir()
    return [item.name for item in sorted(folder.iterdir(), key=lambda item: item.name.lower())
            if item.is_file() and not item.is_symlink() and item.suffix.lower() in ALLOWED_UPLOAD_SUFFIXES]


def delete_upload(filename):
    path = upload_path(filename)
    if not path.is_file() or path.is_symlink():
        return False
    path.unlink()
    return True


def list_outputs():
    folder = outputs_dir()
    return [item.name for item in sorted(folder.iterdir(), key=lambda item: item.name.lower())
            if item.is_file() and not item.is_symlink() and item.suffix.lower() in ALLOWED_OUTPUT_SUFFIXES]


def delete_output(filename):
    path = output_path(filename)
    if not path.is_file() or path.is_symlink():
        return False
    path.unlink()
    return True


def extract_full_upload(filename):
    """Extract full readable text from one validated upload without context-token capping."""
    path = upload_path(filename)
    if not path.is_file() or path.is_symlink():
        raise ValueError("uploaded file not found")
    if path.stat().st_size > config.MAX_UPLOAD_BYTES:
        raise ValueError("uploaded file exceeds the allowed size")
    if path.suffix.lower() in {".csv", ".txt"}:
        try:
            return path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError("file must be valid UTF-8 text") from error
    return extract_document(path)


def extract_upload(filename, max_tokens):
    return cap_text(extract_full_upload(filename), max_tokens)
