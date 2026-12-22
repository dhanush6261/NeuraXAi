"""Versioned export and atomic import for local NeuraXAi memory."""

from contextlib import closing

from core import db, memory


VERSION = 1


def _validate(payload):
    if not isinstance(payload, dict) or payload.get("version") != VERSION:
        raise ValueError("Unsupported or malformed memory backup.")
    facts = payload.get("facts")
    sessions = payload.get("sessions")
    if not isinstance(facts, dict) or not isinstance(sessions, list):
        raise ValueError("Unsupported or malformed memory backup.")

    seen_ids = set()
    message_count = 0
    for session in sessions:
        if not isinstance(session, dict):
            raise ValueError("Unsupported or malformed memory backup.")
        session_id = session.get("id")
        if (
            isinstance(session_id, bool)
            or not isinstance(session_id, int)
            or session_id < 1
            or session_id in seen_ids
            or not isinstance(session.get("title"), str)
            or not isinstance(session.get("created_at"), str)
            or not isinstance(session.get("messages"), list)
        ):
            raise ValueError("Unsupported or malformed memory backup.")
        seen_ids.add(session_id)
        for message in session["messages"]:
            if not (
                isinstance(message, dict)
                and message.get("role") in {"user", "assistant"}
                and isinstance(message.get("content"), str)
                and isinstance(message.get("created_at"), str)
            ):
                raise ValueError("Unsupported or malformed memory backup.")
            message_count += 1
    return facts, sessions, message_count


def export_memory():
    with closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        facts = {
            key: db.decode_value(value)
            for key, value in conn.execute("SELECT key, value FROM facts ORDER BY key")
        }
        sessions = []
        for session_id, title, created_at in conn.execute(
            "SELECT id, title, created_at FROM sessions ORDER BY id"
        ):
            messages = [
                {"role": role, "content": content, "created_at": message_created_at}
                for role, content, message_created_at in conn.execute(
                    """
                    SELECT role, content, created_at FROM messages
                    WHERE session_id = ? ORDER BY id
                    """,
                    (session_id,),
                )
            ]
            sessions.append(
                {
                    "id": session_id,
                    "title": title,
                    "created_at": created_at,
                    "messages": messages,
                }
            )
    return {"version": VERSION, "facts": facts, "sessions": sessions}


def preview_memory(payload):
    facts, sessions, message_count = _validate(payload)
    return {"facts": len(facts), "sessions": len(sessions), "messages": message_count}


def import_memory(payload, mode):
    facts, sessions, message_count = _validate(payload)
    with memory._WRITE_LOCK, closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            if mode == "replace":
                conn.execute("DELETE FROM facts")
                conn.execute("DELETE FROM messages")
                conn.execute("DELETE FROM sessions")
                _insert_replace(conn, facts, sessions)
                db.purge_search_index(conn)
            else:
                _insert_merge(conn, facts, sessions)
            conn.execute("COMMIT")
            if mode == "replace":
                db.checkpoint_wal(conn)
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
    return {"facts": len(facts), "sessions": len(sessions), "messages": message_count}


def _insert_replace(conn, facts, sessions):
    conn.executemany(
        "INSERT INTO facts (key, value) VALUES (?, ?)",
        ((key, db.encode_value(value)) for key, value in facts.items()),
    )
    for session in sessions:
        conn.execute(
            "INSERT INTO sessions (id, title, created_at) VALUES (?, ?, ?)",
            (session["id"], session["title"], session["created_at"]),
        )
        conn.executemany(
            """
            INSERT INTO messages (session_id, role, content, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                (session["id"], message["role"], message["content"], message["created_at"])
                for message in session["messages"]
            ),
        )
    # /chat without a session_id, clear_memory() and session deletion all rely
    # on the default chat existing, even if the backup didn't include it.
    if db.DEFAULT_SESSION not in {session["id"] for session in sessions}:
        conn.execute(
            "INSERT INTO sessions (id, title) VALUES (?, 'Default')",
            (db.DEFAULT_SESSION,),
        )


def _insert_merge(conn, facts, sessions):
    conn.executemany(
        """
        INSERT INTO facts (key, value) VALUES (?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = CURRENT_TIMESTAMP
        """,
        ((key, db.encode_value(value)) for key, value in facts.items()),
    )
    for session in sessions:
        cursor = conn.execute(
            "INSERT INTO sessions (title, created_at) VALUES (?, ?)",
            (session["title"], session["created_at"]),
        )
        session_id = cursor.lastrowid
        conn.executemany(
            """
            INSERT INTO messages (session_id, role, content, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                (session_id, message["role"], message["content"], message["created_at"])
                for message in session["messages"]
            ),
        )
