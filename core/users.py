"""Per-user account storage and PBKDF2-HMAC-SHA256 authentication for NeuraXAi."""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import sqlite3
import time
from contextlib import closing

from core import db, memory

_PBKDF2_ITERATIONS = 210_000
_VALID_ROLES = {"admin", "member"}
_USERNAME_RE = re.compile(r"^[a-zA-Z0-9._-]{2,32}$")


def _normalize_username(username: str) -> str:
    return (username or "").strip().lower()


def _hash_password(password: str, salt: bytes | None = None) -> str:
    if not isinstance(password, str) or len(password) < 4:
        raise ValueError("Password must be at least 4 characters.")
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    if not password or not stored or "$" not in stored:
        return False
    parts = stored.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    try:
        iterations = int(parts[1])
        salt = bytes.fromhex(parts[2])
        expected = bytes.fromhex(parts[3])
    except ValueError:
        return False
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(candidate, expected)


def _row_to_user(row) -> dict:
    return {
        "id": int(row[0]),
        "username": row[1],
        "role": row[2],
        "active": bool(row[3]),
        "created_at": float(row[4]),
    }


def create_user(username: str, password: str, role: str = "member") -> dict:
    """Create a new user account with a salted PBKDF2 password hash."""
    norm = _normalize_username(username)
    if not _USERNAME_RE.match(norm):
        raise ValueError("Username must be 2-32 chars (letters, digits, '.', '_', '-').")
    role = (role or "member").strip().lower()
    if role not in _VALID_ROLES:
        raise ValueError("Role must be 'admin' or 'member'.")
    pw_hash = _hash_password(password)
    now = time.time()
    with memory._WRITE_LOCK, closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        try:
            cursor = conn.execute(
                """
                INSERT INTO users (username, password_hash, role, active, created_at)
                VALUES (?, ?, ?, 1, ?)
                """,
                (norm, pw_hash, role, now),
            )
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"Username '{norm}' already exists.") from exc
        user_id = cursor.lastrowid
        conn.execute(
            "INSERT INTO sessions (title, user_id) VALUES (?, ?)",
            ("Default", user_id),
        )
    return {"id": int(user_id), "username": norm, "role": role, "active": True, "created_at": now}


def authenticate_user(username: str, password: str) -> dict | None:
    """Verify username/password and return public user dict if active, else None."""
    norm = _normalize_username(username)
    if not norm or not password:
        return None
    with closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        row = conn.execute(
            "SELECT id, username, role, active, created_at, password_hash FROM users WHERE username = ?",
            (norm,),
        ).fetchone()
    if row is None or not row[3]:
        return None
    if not _verify_password(password, row[5]):
        return None
    return _row_to_user(row[:5])


def get_user(user_id: int) -> dict | None:
    """Return a user's public metadata by ID, or None if not found."""
    with closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        row = conn.execute(
            "SELECT id, username, role, active, created_at FROM users WHERE id = ?",
            (int(user_id),),
        ).fetchone()
    return None if row is None else _row_to_user(row)


def list_users() -> list[dict]:
    """Return all user accounts ordered by ID (without password hashes)."""
    with closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        rows = conn.execute(
            "SELECT id, username, role, active, created_at FROM users ORDER BY id"
        ).fetchall()
    return [_row_to_user(row) for row in rows]


def set_user_active(user_id: int, active: bool) -> dict | None:
    """Enable or suspend a user account (owner user_id=1 cannot be suspended)."""
    uid = int(user_id)
    if uid == 1 and not active:
        raise ValueError("Cannot suspend the primary owner account.")
    with memory._WRITE_LOCK, closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        cursor = conn.execute(
            "UPDATE users SET active = ? WHERE id = ?",
            (1 if active else 0, uid),
        )
        if cursor.rowcount == 0:
            return None
        row = conn.execute(
            "SELECT id, username, role, active, created_at FROM users WHERE id = ?",
            (uid,),
        ).fetchone()
    return None if row is None else _row_to_user(row)


def change_user_password(user_id: int, current_password: str, new_password: str) -> dict:
    """Allow a signed-in user to change their own password after verifying current_password."""
    uid = int(user_id)
    if uid == 1:
        raise ValueError("Primary owner account does not use a password.")
    with closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        row = conn.execute(
            "SELECT id, username, role, active, created_at, password_hash FROM users WHERE id = ?",
            (uid,),
        ).fetchone()
    if row is None or not row[3]:
        raise ValueError("User account not found or suspended.")
    if not _verify_password(current_password, row[5]):
        raise ValueError("Current password is incorrect.")
    pw_hash = _hash_password(new_password)
    with memory._WRITE_LOCK, closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (pw_hash, uid))
    return _row_to_user(row[:5])


def forgot_reset_password(username: str, new_password: str) -> dict | None:
    """Self-service password reset for a non-owner active user."""
    norm = _normalize_username(username)
    if not norm:
        raise ValueError("Username is required.")
    pw_hash = _hash_password(new_password)
    with memory._WRITE_LOCK, closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        row = conn.execute(
            "SELECT id, username, role, active, created_at FROM users WHERE username = ?",
            (norm,),
        ).fetchone()
        if row is None or int(row[0]) == 1 or not row[3]:
            return None
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (pw_hash, int(row[0])))
    return _row_to_user(row)
