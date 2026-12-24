"""Office LAN server authentication, brute-force rate limiting, and host device approval."""

import hmac
import ipaddress
import json
import os
from pathlib import Path
import secrets
import threading
import time

from core import config
from safety.secrets import get_secret

_LOCK = threading.Lock()
_MAX_ATTEMPTS = 5
_LOCKOUT_SECONDS = 60.0
_ATTEMPTS: dict[str, list[float]] = {}

PUBLIC_LAN_PATHS = frozenset({"/", "/health", "/lan/status", "/lan/login", "/lan/logout"})
HOST_ONLY_PREFIXES = ("/lan/devices", "/safety/resume", "/mcp/")


def is_loopback_ip(ip_text: str | None) -> bool:
    """Return True when ip_text is the host machine loopback address."""
    if not ip_text:
        return False
    raw = str(ip_text).split("%", 1)[0].strip()
    try:
        addr = ipaddress.ip_address(raw)
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped
    return addr.is_loopback


def get_lan_passcode() -> str | None:
    """Read the host LAN passcode from environment without persisting it."""
    return get_secret("LAN_PASSCODE") or os.environ.get("NEURAXAI_LAN_PASSCODE") or None


def verify_passcode(candidate: str) -> bool:
    """Constant-time check against the configured host LAN passcode."""
    expected = get_lan_passcode()
    if not expected or not isinstance(candidate, str) or not candidate:
        return False
    return hmac.compare_digest(candidate.encode("utf-8"), expected.encode("utf-8"))


def check_rate_limit(ip_text: str, *, now: float | None = None) -> tuple[bool, int]:
    """Return (allowed, retry_after_seconds) for login attempts from ip_text."""
    ts = time.monotonic() if now is None else now
    cutoff = ts - _LOCKOUT_SECONDS
    with _LOCK:
        recent = [t for t in _ATTEMPTS.get(ip_text, []) if t > cutoff]
        _ATTEMPTS[ip_text] = recent
        if len(recent) >= _MAX_ATTEMPTS:
            retry_after = max(1, int(_LOCKOUT_SECONDS - (ts - recent[0])))
            return False, retry_after
        return True, 0


def record_failed_attempt(ip_text: str, *, now: float | None = None) -> None:
    ts = time.monotonic() if now is None else now
    with _LOCK:
        _ATTEMPTS.setdefault(ip_text, []).append(ts)


def clear_failed_attempts(ip_text: str) -> None:
    with _LOCK:
        _ATTEMPTS.pop(ip_text, None)


def _devices_path(path=None) -> Path:
    return Path(path) if path is not None else Path(config.DATA_DIR) / "lan_devices.json"


def _load_devices(path=None) -> dict[str, dict]:
    target = _devices_path(path)
    if not target.exists():
        return {}
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_devices(devices: dict[str, dict], path=None) -> None:
    target = _devices_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(devices, indent=2, sort_keys=True), encoding="utf-8")


def register_or_get_device(device_id: str | None, *, label: str = "", ip: str = "", path=None) -> dict:
    """Register a LAN client device as pending unless already approved/revoked."""
    now = time.time()
    clean_id = (device_id or "").strip()[:32] or secrets.token_hex(8)
    clean_label = (label or "Office Browser").strip()[:80]
    with _LOCK:
        devices = _load_devices(path)
        existing = devices.get(clean_id)
        if existing is not None:
            existing["ip"] = ip or existing.get("ip", "")
            existing["updated_at"] = now
            _save_devices(devices, path)
            return existing
        entry = {
            "id": clean_id,
            "label": clean_label,
            "ip": ip,
            "status": "pending",
            "requested_at": now,
            "updated_at": now,
        }
        devices[clean_id] = entry
        _save_devices(devices, path)
        return entry


def set_device_status(device_id: str, status: str, *, path=None) -> dict | None:
    if status not in ("approved", "revoked", "pending"):
        raise ValueError("invalid device status")
    with _LOCK:
        devices = _load_devices(path)
        entry = devices.get(device_id)
        if entry is None:
            return None
        entry["status"] = status
        entry["updated_at"] = time.time()
        _save_devices(devices, path)
        return entry


def is_device_approved(device_id: str | None, *, path=None) -> bool:
    if not device_id:
        return False
    with _LOCK:
        devices = _load_devices(path)
        entry = devices.get(device_id)
        return bool(entry and entry.get("status") == "approved")


def list_devices(*, path=None) -> list[dict]:
    with _LOCK:
        devices = _load_devices(path)
        return sorted(devices.values(), key=lambda d: d.get("updated_at", 0), reverse=True)
