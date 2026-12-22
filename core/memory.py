import glob
import os
import re
import sqlite3
import threading
from contextlib import closing

from core import config, db


MEMORY_FILE = os.path.join(config.DATA_DIR, "memory.json")
SESSION_TITLE_LIMIT = 60
_WRITE_LOCK = threading.Lock()


def db_path():
    return os.path.join(os.path.dirname(MEMORY_FILE), "neuraxai.db")


def load_memory():
    with closing(db.connect(db_path(), MEMORY_FILE)) as conn, conn:
        conn.execute("BEGIN")
        facts = {
            key: db.decode_value(value)
            for key, value in conn.execute("SELECT key, value FROM facts")
        }
        history = [
            {"role": role, "content": content}
            for role, content in conn.execute(
                "SELECT role, content FROM messages WHERE session_id = ? ORDER BY id",
                (db.DEFAULT_SESSION,),
            )
        ]
    return {"facts": facts, "history": history}


def save_message(role: str, content: str, session_id: int = db.DEFAULT_SESSION):
    with _WRITE_LOCK, closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        conn.execute(
            "INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)",
            (session_id, role, content),
        )
        if role == "user":
            title = " ".join(content.split())[:SESSION_TITLE_LIMIT]
            if title:
                conn.execute(
                    """
                    UPDATE sessions SET title = ?
                    WHERE id = ? AND title IN ('Default', 'New chat')
                    """,
                    (title, session_id),
                )


def get_history(session_id: int = db.DEFAULT_SESSION):
    with closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT 10",
            (session_id,),
        ).fetchall()
    return "\n".join(
        f"{'User' if role == 'user' else 'Assistant'}: {content}"
        for role, content in reversed(rows)
    )


def save_user_name(name: str):
    with _WRITE_LOCK, closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        conn.execute(
            """
            INSERT INTO facts (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=CURRENT_TIMESTAMP
            """,
            ("user_name", db.encode_value(name.strip())),
        )


def get_user_name():
    with closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        row = conn.execute("SELECT value FROM facts WHERE key = ?", ("user_name",)).fetchone()
    if row is None:
        return None
    value = db.decode_value(row[0])
    return value if isinstance(value, str) else None



def list_sessions():
    with closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        rows = conn.execute("SELECT id, title FROM sessions ORDER BY id DESC").fetchall()
    return [{"id": session_id, "title": title} for session_id, title in rows]


def create_session(title="New chat"):
    title = " ".join(title.split())[:SESSION_TITLE_LIMIT] or "New chat"
    with _WRITE_LOCK, closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        cursor = conn.execute("INSERT INTO sessions (title) VALUES (?)", (title,))
    return {"id": cursor.lastrowid, "title": title}


def session_exists(session_id: int) -> bool:
    with closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        row = conn.execute("SELECT 1 FROM sessions WHERE id = ?", (session_id,)).fetchone()
    return row is not None


def get_session_messages(session_id: int):
    with closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE session_id = ? ORDER BY id",
            (session_id,),
        ).fetchall()
    return [{"role": role, "content": content} for role, content in rows]


def get_session_message_records(session_id: int):
    """Return ordered messages with stable IDs for summary checkpoints."""
    with closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        rows = conn.execute(
            "SELECT id, role, content FROM messages WHERE session_id = ? ORDER BY id",
            (session_id,),
        ).fetchall()
    return [{"id": message_id, "role": role, "content": content} for message_id, role, content in rows]


def get_session_summary(session_id: int):
    with closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        row = conn.execute(
            "SELECT content, through_message_id FROM session_summaries WHERE session_id = ?",
            (session_id,),
        ).fetchone()
    return None if row is None else {"content": row[0], "through_message_id": row[1]}


def save_session_summary(session_id: int, content: str, through_message_id: int):
    with _WRITE_LOCK, closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        conn.execute(
            """
            INSERT INTO session_summaries (session_id, content, through_message_id)
            VALUES (?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                content = excluded.content,
                through_message_id = excluded.through_message_id
            -- Never replace a summary with one that covers fewer messages.
            WHERE excluded.through_message_id > session_summaries.through_message_id
            """,
            (session_id, content, through_message_id),
        )


def delete_session(session_id: int) -> bool:
    with _WRITE_LOCK, closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        cursor = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        if cursor.rowcount == 1:
            db.purge_search_index(conn)
            db.checkpoint_wal(conn)
    return cursor.rowcount == 1


def get_facts():
    with closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        rows = conn.execute(
            "SELECT key, value FROM facts WHERE key != 'user_name'"
        ).fetchall()
    return {
        key: value
        for key, raw in rows
        if isinstance((value := db.decode_value(raw)), list)
    }


def _fact_key(value: str) -> str:
    """Compare fact values ignoring case and trailing sentence punctuation."""
    return value.rstrip(".,;:!? ").casefold()


def add_fact(category: str, value: str) -> bool:
    value = " ".join(value.split())
    if not value:
        return False
    with _WRITE_LOCK, closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        row = conn.execute("SELECT value FROM facts WHERE key = ?", (category,)).fetchone()
        values = db.decode_value(row[0]) if row else []
        if not isinstance(values, list):
            values = []
        if any(_fact_key(item) == _fact_key(value) for item in values):
            return False
        values.append(value)
        conn.execute(
            """
            INSERT INTO facts (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET
                value = excluded.value, updated_at = CURRENT_TIMESTAMP
            """,
            (category, db.encode_value(values)),
        )
    return True


def remove_fact(category: str, value: str) -> bool:
    with _WRITE_LOCK, closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        row = conn.execute("SELECT value FROM facts WHERE key = ?", (category,)).fetchone()
        values = db.decode_value(row[0]) if row else []
        if not isinstance(values, list):
            return False
        kept = [item for item in values if _fact_key(item) != _fact_key(value)]
        if len(kept) == len(values):
            return False
        if kept:
            conn.execute(
                "UPDATE facts SET value = ?, updated_at = CURRENT_TIMESTAMP WHERE key = ?",
                (db.encode_value(kept), category),
            )
        else:
            conn.execute("DELETE FROM facts WHERE key = ?", (category,))
        db.checkpoint_wal(conn)
    return True


def list_memory_facts():
    """Return all saved facts in a UI-friendly category/value form."""
    with closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        rows = conn.execute("SELECT key, value FROM facts ORDER BY key").fetchall()

    facts = []
    for category, raw in rows:
        value = db.decode_value(raw)
        values = value if isinstance(value, list) else [value]
        facts.extend(
            {"category": category, "value": item}
            for item in values
            if isinstance(item, str) and item
        )
    return facts


def update_memory_fact(category: str, previous_value: str | None, value: str) -> bool:
    """Replace one memory entry while preserving every other category value.

    Returns False when the entry doesn't exist; raises ValueError when the new
    value is blank or would duplicate another saved value.
    """
    value = " ".join(value.split())
    if not value:
        raise ValueError("The new value can't be empty.")
    if category == "user_name":
        if previous_value not in (None, get_user_name()):
            return False
        save_user_name(value)
        return True

    with _WRITE_LOCK, closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        row = conn.execute("SELECT value FROM facts WHERE key = ?", (category,)).fetchone()
        values = db.decode_value(row[0]) if row else []
        if not isinstance(values, list) or previous_value not in values:
            return False
        if any(item.casefold() == value.casefold() and item != previous_value for item in values):
            raise ValueError(f"{value} is already saved under {category}.")
        values[values.index(previous_value)] = value
        conn.execute(
            "UPDATE facts SET value = ?, updated_at = CURRENT_TIMESTAMP WHERE key = ?",
            (db.encode_value(values), category),
        )
    return True


def delete_memory_fact(category: str, value: str) -> bool:
    if category == "user_name":
        with _WRITE_LOCK, closing(db.connect(db_path(), MEMORY_FILE)) as conn:
            cursor = conn.execute("DELETE FROM facts WHERE key = ?", (category,))
        return cursor.rowcount == 1
    return remove_fact(category, value)


def clear_memory():
    """Wipe all memory so none of it stays readable on disk.

    Recreates the single default session. Besides deleting the rows, this
    compacts the search index, rewrites the database file (VACUUM) so freed
    pages holding old text are dropped, and removes the legacy JSON memory
    and its .bak/.corrupt copies from the JSON-to-SQLite upgrade.
    """
    with _WRITE_LOCK:
        with closing(db.connect(db_path(), MEMORY_FILE)) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                conn.execute("DELETE FROM facts")
                conn.execute("DELETE FROM messages")
                conn.execute("DELETE FROM sessions")
                conn.execute("DELETE FROM kb_documents")
                conn.execute("DELETE FROM metadata WHERE key = ?", (db._BACKUP_PENDING_KEY,))
                conn.execute(
                    "INSERT INTO sessions (id, title) VALUES (?, 'Default')",
                    (db.DEFAULT_SESSION,),
                )
                db.purge_search_index(conn)
                conn.execute("COMMIT")
            except BaseException:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
            conn.execute("VACUUM")
            db.checkpoint_wal(conn)
        _remove_legacy_memory_files()


def _remove_legacy_memory_files():
    """Delete memory.json and the copies the JSON-to-SQLite upgrade kept."""
    paths = [MEMORY_FILE, MEMORY_FILE + ".bak"]
    paths += glob.glob(glob.escape(MEMORY_FILE) + ".corrupt-*")
    for path in paths:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass


def _fts_query(text: str) -> str:
    """Turn search-box text into an FTS5 query that treats it as plain words.

    Each whitespace-separated term becomes a quoted string, so punctuation
    ("node.js", "C++", "what's") and FTS keywords (AND, NOT) are just text.
    Terms are ANDed. A term ending in a word of two or more characters is
    prefix-matched, so "decorator" finds "decorators" and "pyth" finds
    "Python" while typing; "C++" stays exact instead of matching every "c...".
    """
    parts = []
    for term in text.split():
        if not re.search(r"\w", term):
            continue
        phrase = '"' + term.replace('"', '""') + '"'
        last_word = re.search(r"(\w+)$", term)
        if last_word and len(last_word.group(1)) >= 2:
            phrase += "*"
        parts.append(phrase)
    return " ".join(parts)


def search_messages(query: str):
    """Find matching messages without exposing raw FTS query errors to callers."""
    fts_query = _fts_query(query)
    if not fts_query:
        return []
    with closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        try:
            rows = conn.execute(
                """
                SELECT
                    messages.session_id,
                    sessions.title,
                    messages.created_at,
                    snippet(message_search, 0, '<mark>', '</mark>', '…', 12)
                FROM message_search
                JOIN messages ON messages.id = message_search.rowid
                JOIN sessions ON sessions.id = messages.session_id
                WHERE message_search MATCH ?
                ORDER BY rank
                LIMIT 20
                """,
                (fts_query,),
            ).fetchall()
        except sqlite3.OperationalError:
            return []
    return [
        {
            "session_id": session_id,
            "title": title,
            "created_at": created_at,
            "snippet": snippet,
        }
        for session_id, title, created_at, snippet in rows
    ]
