"""Emergency stop (kill-switch) state shared safely across requests and worker processes."""

import json
from pathlib import Path
import threading
import time

from core import config

_LOCK = threading.Lock()


def _flag_path(path=None) -> Path:
    return Path(path) if path is not None else Path(config.DATA_DIR) / "kill_switch.json"


def status(path=None) -> dict:
    """Return current emergency stop state."""
    target = _flag_path(path)
    with _LOCK:
        if not target.exists():
            return {"active": False, "reason": None, "activated_at": None}
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {"active": True, "reason": "kill-switch flag unreadable", "activated_at": None}
        return {
            "active": bool(data.get("active", True)),
            "reason": data.get("reason"),
            "activated_at": data.get("activated_at"),
        }


def is_killed(path=None) -> bool:
    """Return True when the emergency stop kill-switch is active."""
    return bool(status(path=path)["active"])


def activate(reason: str = "manual emergency stop", path=None) -> dict:
    """Activate the emergency stop kill-switch."""
    target = _flag_path(path)
    state = {
        "active": True,
        "reason": (reason or "manual emergency stop").strip()[:200],
        "activated_at": time.time(),
    }
    with _LOCK:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(state), encoding="utf-8")
    return state


def reset(path=None) -> dict:
    """Clear the emergency stop kill-switch."""
    target = _flag_path(path)
    with _LOCK:
        if target.exists():
            target.unlink()
    return {"active": False, "reason": None, "activated_at": None}
