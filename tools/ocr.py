"""Optional local Tesseract OCR adapter for scanned documents and images."""

from pathlib import Path
import shutil
import subprocess  # nosec B404

_ALLOWED_OCR_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"})


class OCRUnavailableError(RuntimeError):
    """Raised when no local OCR binary (tesseract) is available."""


def is_ocr_available() -> bool:
    return shutil.which("tesseract") is not None


def ocr_image_file(path: str | Path, *, language: str = "eng", timeout: float = 30.0) -> str:
    """Run local tesseract CLI on an image file without shell expansion."""
    target = Path(path)
    if not target.is_file():
        raise FileNotFoundError(f"OCR target not found: {target.name}")
    if target.suffix.lower() not in _ALLOWED_OCR_EXTENSIONS:
        raise ValueError("unsupported image format for OCR")
    tesseract_bin = shutil.which("tesseract")
    if not tesseract_bin:
        raise OCRUnavailableError("Tesseract OCR is not installed on this machine.")
    lang_code = "eng+tel" if str(language).lower().startswith("tel") else "eng"
    proc = subprocess.run(  # nosec B603
        [tesseract_bin, str(target), "stdout", "-l", lang_code],
        capture_output=True,
        text=True,
        timeout=timeout,
        shell=False,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "OCR command failed")
    return proc.stdout.strip()
