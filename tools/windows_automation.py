"""Opt-in, allowlisted Windows automation tools gated by Stage 12 safety controls."""

from pathlib import Path
import subprocess  # nosec B404

from core import config
from safety import kill_switch
from safety.journal import UndoJournal
from safety.paths import allowed_path

_ALLOWED_APPS = {
    "notepad": ["notepad.exe"],
    "calculator": ["calc.exe"],
    "explorer": ["explorer.exe"],
    "paint": ["mspaint.exe"],
}


def list_allowed_apps() -> str:
    """Return the comma-separated list of allowlisted Windows applications."""
    return "Allowlisted apps: " + ", ".join(sorted(_ALLOWED_APPS))


def _require_automation_ready():
    if kill_switch.is_killed():
        raise PermissionError("emergency stop is active")
    if not config.AUTOMATION_ENABLED:
        raise PermissionError("Windows automation is disabled (set NEURAXAI_AUTOMATION_ENABLED=true)")


def launch_app(app_name: str) -> str:
    """Launch an allowlisted Windows application safely without shell expansion."""
    _require_automation_ready()
    if not isinstance(app_name, str) or not app_name.strip():
        raise ValueError("app_name must be a non-empty string")
    key = app_name.strip().lower()
    cmd = _ALLOWED_APPS.get(key)
    if cmd is None:
        raise ValueError(f"app not allowlisted: {key}")
    subprocess.Popen(cmd, shell=False)  # nosec B603
    UndoJournal().record(
        tool="launch_app",
        description=f"Launched {key}",
        undo_action="noop_process_launch",
        payload={"app": key},
    )
    return f"Launched {key}"


def create_note(filename: str, content: str) -> str:
    """Create or update a UTF-8 note inside DATA_DIR/notes with undo journaling."""
    _require_automation_ready()
    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("filename is required")
    if not isinstance(content, str):
        raise ValueError("content must be a string")
    notes_root = Path(config.DATA_DIR) / "notes"
    notes_root.mkdir(parents=True, exist_ok=True)
    clean_name = filename.strip()
    if not clean_name.lower().endswith(".txt"):
        clean_name += ".txt"
    target = allowed_path(notes_root / clean_name, [notes_root])
    previous = target.read_text(encoding="utf-8") if target.exists() else None
    target.write_text(content, encoding="utf-8")
    UndoJournal().record(
        tool="create_note",
        description=f"Wrote note {target.name}",
        undo_action="restore_note",
        payload={"path": str(target), "previous": previous},
    )
    return f"Saved note: {target.name}"
