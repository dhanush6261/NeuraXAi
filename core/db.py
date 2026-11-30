"""Open the local SQLite database and migrate legacy memory on first use."""

import json
import logging
import os
import sqlite3
import time


TIMEOUT = 5.0
DEFAULT_SESSION = 1
_BACKUP_PENDING_KEY = "legacy_backup_pending"
_LOG = logging.getLogger(__name__)


def connect(path, legacy_json=None) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path, timeout=TIMEOUT, isolation_level=None)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        if _user_version(conn) == 0:
            _initialize(conn, legacy_json)
        _migrate(conn)
        _retry_pending_backup(conn)
    except BaseException:
        conn.close()
        raise
    return conn


def _user_version(conn):
    return conn.execute("PRAGMA user_version").fetchone()[0]


def _initialize(conn, legacy_json):
    imported = False
    conn.execute("BEGIN IMMEDIATE")
    try:
        if _user_version(conn) == 0:
            _create_schema(conn)
            if legacy_json is not None:
                legacy_json = os.fspath(legacy_json)
                imported = _import_legacy(conn, legacy_json)
                if imported:
                    conn.execute(
                        "INSERT INTO metadata (key, value) VALUES (?, ?)",
                        (_BACKUP_PENDING_KEY, legacy_json),
                    )
            conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


def _retry_pending_backup(conn):
    row = conn.execute(
        "SELECT value FROM metadata WHERE key = ?", (_BACKUP_PENDING_KEY,)
    ).fetchone()
    if row is None:
        return

    legacy_json = row[0]
    try:
        os.replace(legacy_json, legacy_json + ".bak")
    except FileNotFoundError:
        _LOG.warning("Imported memory file is missing before backup: %s", legacy_json)
    except OSError as err:
        _LOG.warning("Could not back up imported memory file %s: %s", legacy_json, err)
    else:
        conn.execute("DELETE FROM metadata WHERE key = ?", (_BACKUP_PENDING_KEY,))


def _create_schema(conn):
    conn.execute("""
        CREATE TABLE sessions (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("CREATE INDEX messages_session_id_id ON messages(session_id, id)")
    conn.execute("""
        CREATE TABLE facts (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE metadata (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)
    conn.execute("INSERT INTO sessions (id, title) VALUES (?, 'Default')", (DEFAULT_SESSION,))
    conn.execute("PRAGMA user_version = 1")



def _migrate(conn):
    """Apply forward-only schema upgrades after the initial database setup."""
    if _user_version(conn) >= 2:
        return
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute(
            "CREATE VIRTUAL TABLE message_search USING fts5(content, session_id UNINDEXED)"
        )
        conn.execute(
            """
            INSERT INTO message_search(rowid, content, session_id)
            SELECT id, content, session_id FROM messages
            """
        )
        conn.execute(
            """
            CREATE TRIGGER messages_search_insert AFTER INSERT ON messages BEGIN
                INSERT INTO message_search(rowid, content, session_id)
                VALUES (new.id, new.content, new.session_id);
            END
            """
        )
        conn.execute(
            """
            CREATE TRIGGER messages_search_update
            AFTER UPDATE OF content, session_id ON messages BEGIN
                DELETE FROM message_search WHERE rowid = old.id;
                INSERT INTO message_search(rowid, content, session_id)
                VALUES (new.id, new.content, new.session_id);
            END
            """
        )
        conn.execute(
            """
            CREATE TRIGGER messages_search_delete AFTER DELETE ON messages BEGIN
                DELETE FROM message_search WHERE rowid = old.id;
            END
            """
        )
        conn.execute("PRAGMA user_version = 2")
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise

def _import_legacy(conn, path):
    try:
        with open(path, "r", encoding="utf-8") as source:
            data = json.load(source)
    except FileNotFoundError:
        return False
    except (json.JSONDecodeError, UnicodeDecodeError):
        data = None

    if not _is_valid(data):
        _backup_corrupt(path)
        return False

    conn.executemany(
        "INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)",
        (
            (DEFAULT_SESSION, _as_text(message["role"]), _as_text(message["content"]))
            for message in data.get("history", [])
        ),
    )
    conn.executemany(
        "INSERT INTO facts (key, value) VALUES (?, ?)",
        ((key, encode_value(value)) for key, value in data.get("facts", {}).items()),
    )
    return True


def encode_value(value):
    """Store every fact as JSON so its original JSON type can be restored."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def decode_value(value):
    """Restore typed facts; tolerate rows written by an earlier text-only build."""
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return value


def _as_text(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def _is_valid(data) -> bool:
    if not isinstance(data, dict):
        return False
    if not isinstance(data.get("facts", {}), dict):
        return False
    history = data.get("history", [])
    return isinstance(history, list) and all(
        isinstance(message, dict) and "role" in message and "content" in message
        for message in history
    )


def _backup_corrupt(path):
    """Move an unreadable file aside so its bytes are never overwritten."""
    os.replace(path, f"{path}.corrupt-{time.strftime('%Y%m%d-%H%M%S')}")
