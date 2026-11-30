import os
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


def create_session():
    with _WRITE_LOCK, closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        cursor = conn.execute("INSERT INTO sessions (title) VALUES ('New chat')")
    return {"id": cursor.lastrowid, "title": "New chat"}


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


def delete_session(session_id: int) -> bool:
    with _WRITE_LOCK, closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        cursor = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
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


def add_fact(category: str, value: str) -> bool:
    value = " ".join(value.split())
    if not value:
        return False
    with _WRITE_LOCK, closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        row = conn.execute("SELECT value FROM facts WHERE key = ?", (category,)).fetchone()
        values = db.decode_value(row[0]) if row else []
        if not isinstance(values, list):
            values = []
        if any(item.casefold() == value.casefold() for item in values):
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
        kept = [item for item in values if item.casefold() != value.casefold()]
        if len(kept) == len(values):
            return False
        conn.execute(
            "UPDATE facts SET value = ?, updated_at = CURRENT_TIMESTAMP WHERE key = ?",
            (db.encode_value(kept), category),
        )
    return True
