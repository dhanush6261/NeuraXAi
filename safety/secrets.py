"""Environment-backed secret lookup and redaction helpers (never persisted to SQLite/logs)."""

import os

_SECRET_PREFIX = "NEURAXAI_SECRET_"  # nosec B105


def get_secret(name: str, *, allow_unprefixed: bool = False) -> str | None:
    """Read a secret from environment variables without ever logging or storing it."""
    if not isinstance(name, str) or not name.strip():
        return None
    normalized = name.strip().upper()
    prefixed = normalized if normalized.startswith(_SECRET_PREFIX) else f"{_SECRET_PREFIX}{normalized}"
    value = os.environ.get(prefixed)
    if value:
        return value
    if allow_unprefixed:
        return os.environ.get(normalized) or None
    return None


def mask_secret(value: str | None) -> str:
    """Return a masked representation suitable for status UI or logs."""
    if not value:
        return ""
    if len(value) <= 4:
        return "***"
    return f"***{value[-4:]}"
