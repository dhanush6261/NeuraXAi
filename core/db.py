"""Open the local SQLite database and migrate legacy memory on first use."""

from contextlib import closing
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
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute(f"PRAGMA busy_timeout = {int(TIMEOUT * 1000)}")
        conn.execute("PRAGMA foreign_keys = ON")
        # Overwrite deleted rows instead of only marking their space free, so a
        # deleted fact or chat isn't left readable inside the database file.
        conn.execute("PRAGMA secure_delete = ON")
        if _user_version(conn) == 0:
            _initialize(conn, legacy_json)
        _migrate(conn)
        _retry_pending_backup(conn)
    except BaseException:
        conn.close()
        raise
    return conn


def checkpoint_wal(conn):
    """Truncate the WAL file so deleted or vacuumed bytes do not linger on disk."""
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")


def backup_database(source_path, destination_path):
    """Create a consistent, WAL-safe SQLite backup copy and verify integrity."""
    source = os.fspath(source_path)
    destination = os.fspath(destination_path)
    os.makedirs(os.path.dirname(destination) or ".", exist_ok=True)
    temp_dest = f"{destination}.tmp-{os.getpid()}"
    try:
        with closing(sqlite3.connect(source, timeout=TIMEOUT)) as src_conn:
            src_conn.execute(f"PRAGMA busy_timeout = {int(TIMEOUT * 1000)}")
            with closing(sqlite3.connect(temp_dest, timeout=TIMEOUT)) as dst_conn:
                src_conn.backup(dst_conn)
                integrity = dst_conn.execute("PRAGMA integrity_check").fetchone()[0]
                if integrity != "ok":
                    raise ValueError(f"backup integrity check failed: {integrity}")
        os.replace(temp_dest, destination)
    except BaseException:
        if os.path.exists(temp_dest):
            os.remove(temp_dest)
        raise
    return destination


def restore_database(backup_path, target_path):
    """Verify a SQLite backup file and restore it atomically to target_path."""
    backup = os.fspath(backup_path)
    target = os.fspath(target_path)
    if not os.path.isfile(backup):
        raise ValueError("backup database file not found")
    with closing(sqlite3.connect(backup, timeout=TIMEOUT)) as check_conn:
        integrity = check_conn.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise ValueError(f"corrupt backup database: {integrity}")
    os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
    temp_target = f"{target}.restore-{os.getpid()}"
    try:
        with closing(sqlite3.connect(backup, timeout=TIMEOUT)) as src_conn:
            with closing(sqlite3.connect(temp_target, timeout=TIMEOUT)) as dst_conn:
                src_conn.backup(dst_conn)
        for suffix in ("-wal", "-shm"):
            sidecar = target + suffix
            if os.path.exists(sidecar):
                os.remove(sidecar)
        os.replace(temp_target, target)
    except BaseException:
        if os.path.exists(temp_target):
            os.remove(temp_target)
        raise
    return target


def purge_search_index(conn):
    """Merge the full-text index so words from deleted messages aren't kept.

    FTS5 only records a deletion until its index segments are merged; with
    secure_delete on, merging overwrites the old segments. Callers running
    inside an explicit transaction should call checkpoint_wal(conn) after COMMIT.
    """
    conn.execute("INSERT INTO message_search(message_search) VALUES ('optimize')")
    conn.execute("INSERT INTO kb_chunks_fts(kb_chunks_fts) VALUES ('optimize')")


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
        conn.execute("DELETE FROM metadata WHERE key = ?", (_BACKUP_PENDING_KEY,))
    except OSError as err:
        _LOG.warning("Could not back up imported memory file %s: %s", legacy_json, err)
    else:
        conn.execute("DELETE FROM metadata WHERE key = ?", (_BACKUP_PENDING_KEY,))


def _create_schema(conn):
    conn.execute("""
        CREATE TABLE sessions (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            user_id INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("CREATE INDEX sessions_user_id_id ON sessions(user_id, id)")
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
    conn.execute("CREATE VIRTUAL TABLE message_search USING fts5(content, session_id UNINDEXED)")
    conn.execute("""
        CREATE TRIGGER messages_search_insert AFTER INSERT ON messages BEGIN
            INSERT INTO message_search(rowid, content, session_id)
            VALUES (new.id, new.content, new.session_id);
        END
    """)
    conn.execute("""
        CREATE TRIGGER messages_search_update AFTER UPDATE OF content, session_id ON messages BEGIN
            DELETE FROM message_search WHERE rowid = old.id;
            INSERT INTO message_search(rowid, content, session_id)
            VALUES (new.id, new.content, new.session_id);
        END
    """)
    conn.execute("""
        CREATE TRIGGER messages_search_delete AFTER DELETE ON messages BEGIN
            DELETE FROM message_search WHERE rowid = old.id;
        END
    """)
    conn.execute("""
        CREATE TABLE session_summaries (
            session_id INTEGER PRIMARY KEY REFERENCES sessions(id) ON DELETE CASCADE,
            content TEXT NOT NULL,
            through_message_id INTEGER NOT NULL
        )
    """)
    _create_request_stats(conn)
    _create_kb_schema(conn)
    _create_workflows_schema(conn)
    _create_users_schema(conn)
    conn.execute("PRAGMA user_version = 8")



def _migrate(conn):
    """Apply forward-only schema upgrades after the initial database setup."""
    version = _user_version(conn)
    if version < 2:
        _migrate_fts(conn)
        version = 2
    if version < 3:
        conn.execute("""
            CREATE TABLE session_summaries (
                session_id INTEGER PRIMARY KEY REFERENCES sessions(id) ON DELETE CASCADE,
                content TEXT NOT NULL,
                through_message_id INTEGER NOT NULL
            )
        """)
        conn.execute("PRAGMA user_version = 3")
        version = 3
    if version < 4:
        _create_request_stats(conn)
        conn.execute("PRAGMA user_version = 4")
        version = 4
    if version < 5:
        _create_kb_schema(conn)
        conn.execute("PRAGMA user_version = 5")
        version = 5
    if version < 6:
        _create_workflows_schema(conn)
        conn.execute("PRAGMA user_version = 6")
    if version < 7:
        _create_users_schema(conn)
        cols = {row[1] for row in conn.execute("PRAGMA table_info(sessions)").fetchall()}
        if "user_id" not in cols:
            conn.execute("ALTER TABLE sessions ADD COLUMN user_id INTEGER NOT NULL DEFAULT 1")
        conn.execute("CREATE INDEX IF NOT EXISTS sessions_user_id_id ON sessions(user_id, id)")
        conn.execute("PRAGMA user_version = 7")
        version = 7
    if version < 8:
        kb_cols = {row[1] for row in conn.execute("PRAGMA table_info(kb_documents)").fetchall()}
        if "user_id" not in kb_cols:
            conn.execute("ALTER TABLE kb_documents ADD COLUMN user_id INTEGER NOT NULL DEFAULT 1")
        conn.execute("CREATE INDEX IF NOT EXISTS kb_documents_user_id ON kb_documents(user_id, id)")
        conn.execute("PRAGMA user_version = 8")


def _create_users_schema(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'member',
            active INTEGER NOT NULL DEFAULT 1,
            created_at REAL NOT NULL DEFAULT 0
        )
    """)
    conn.execute(
        """
        INSERT OR IGNORE INTO users (id, username, password_hash, role, active, created_at)
        VALUES (1, 'owner', '', 'admin', 1, 0)
        """
    )
    conn.execute("""
        CREATE TABLE IF NOT EXISTS user_facts (
            user_id INTEGER NOT NULL,
            key TEXT NOT NULL,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (user_id, key)
        )
    """)


def _create_workflows_schema(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS workflows (
            id TEXT PRIMARY KEY,
            goal TEXT NOT NULL,
            status TEXT NOT NULL,
            steps_json TEXT NOT NULL,
            max_steps INTEGER NOT NULL,
            current_step INTEGER NOT NULL DEFAULT 0,
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL
        )
    """)


def _create_request_stats(conn):
    """Store aggregate-safe request timings without persisting chat content."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS request_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            model TEXT NOT NULL,
            first_token_ms REAL,
            total_ms REAL NOT NULL,
            tokens_per_second REAL,
            success INTEGER NOT NULL CHECK (success IN (0, 1)),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS request_stats_model_id ON request_stats(model, id)")


def _create_kb_schema(conn):
    """Create local Knowledge Base tables and FTS5 index for Stage 9 RAG."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS kb_documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL DEFAULT 1,
            filename TEXT NOT NULL,
            source_hash TEXT NOT NULL,
            chunk_count INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS kb_documents_user_id ON kb_documents(user_id, id)")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS kb_chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            document_id INTEGER NOT NULL REFERENCES kb_documents(id) ON DELETE CASCADE,
            chunk_index INTEGER NOT NULL,
            content TEXT NOT NULL,
            token_estimate INTEGER NOT NULL,
            embedding TEXT
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS kb_chunks_doc_idx ON kb_chunks(document_id, chunk_index)")
    conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS kb_chunks_fts USING fts5(content, document_id UNINDEXED)")
    conn.execute("""
        CREATE TRIGGER IF NOT EXISTS kb_chunks_fts_insert AFTER INSERT ON kb_chunks BEGIN
            INSERT INTO kb_chunks_fts(rowid, content, document_id)
            VALUES (new.id, new.content, new.document_id);
        END
    """)
    conn.execute("""
        CREATE TRIGGER IF NOT EXISTS kb_chunks_fts_update AFTER UPDATE OF content, document_id ON kb_chunks BEGIN
            DELETE FROM kb_chunks_fts WHERE rowid = old.id;
            INSERT INTO kb_chunks_fts(rowid, content, document_id)
            VALUES (new.id, new.content, new.document_id);
        END
    """)
    conn.execute("""
        CREATE TRIGGER IF NOT EXISTS kb_chunks_fts_delete AFTER DELETE ON kb_chunks BEGIN
            DELETE FROM kb_chunks_fts WHERE rowid = old.id;
        END
    """)


def _migrate_fts(conn):
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute(
            "CREATE VIRTUAL TABLE message_search USING fts5(content, session_id UNINDEXED)"
        )
        conn.execute("""
            INSERT INTO message_search(rowid, content, session_id)
            SELECT id, content, session_id FROM messages
        """)
        conn.execute("""
            CREATE TRIGGER messages_search_insert AFTER INSERT ON messages BEGIN
                INSERT INTO message_search(rowid, content, session_id)
                VALUES (new.id, new.content, new.session_id);
            END
        """)
        conn.execute("""
            CREATE TRIGGER messages_search_update
            AFTER UPDATE OF content, session_id ON messages BEGIN
                DELETE FROM message_search WHERE rowid = old.id;
                INSERT INTO message_search(rowid, content, session_id)
                VALUES (new.id, new.content, new.session_id);
            END
        """)
        conn.execute("""
            CREATE TRIGGER messages_search_delete AFTER DELETE ON messages BEGIN
                DELETE FROM message_search WHERE rowid = old.id;
            END
        """)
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
