"""SQLite WAL concurrency, privacy checkpointing, and backup/restore drill tests."""

from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest import mock

from core import config, db, memory


class DatabaseReliabilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        data_dir = Path(self.temp.name) / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        self.db_file = data_dir / "neuraxai.db"
        patcher = mock.patch.object(config, "DATA_DIR", str(data_dir))
        patcher.start()
        self.addCleanup(patcher.stop)
        mem_patcher = mock.patch.object(memory, "MEMORY_FILE", str(data_dir / "memory.json"))
        mem_patcher.start()
        self.addCleanup(mem_patcher.stop)

    def test_connect_enables_wal_busy_timeout_and_secure_delete(self):
        with closing(db.connect(self.db_file)) as conn:
            journal = conn.execute("PRAGMA journal_mode").fetchone()[0]
            busy_timeout = conn.execute("PRAGMA busy_timeout").fetchone()[0]
            secure_delete = conn.execute("PRAGMA secure_delete").fetchone()[0]
            foreign_keys = conn.execute("PRAGMA foreign_keys").fetchone()[0]
        self.assertEqual(journal.lower(), "wal")
        self.assertGreaterEqual(busy_timeout, 5000)
        self.assertEqual(secure_delete, 1)
        self.assertEqual(foreign_keys, 1)

    def test_concurrent_readers_and_writers_succeed_under_wal(self):
        session_id = memory.create_session("Concurrency")["id"]

        def writer(index):
            memory.save_message("user", f"concurrent turn {index}", session_id)

        def reader(_index):
            return len(memory.get_session_messages(session_id))

        with ThreadPoolExecutor(max_workers=6) as pool:
            futures = []
            for idx in range(24):
                futures.append(pool.submit(writer, idx))
                futures.append(pool.submit(reader, idx))
            for future in futures:
                future.result()

        messages = memory.get_session_messages(session_id)
        self.assertEqual(len(messages), 24)

    def test_backup_and_restore_drill_recovers_wal_data(self):
        session_id = memory.create_session("Drill Chat")["id"]
        memory.save_message("user", "remember recovery drill", session_id)
        memory.add_fact("projects", "NeuraXAi WAL")

        backup_path = Path(self.temp.name) / "backup" / "neuraxai-backup.db"
        db.backup_database(self.db_file, backup_path)
        self.assertTrue(backup_path.is_file())

        memory.clear_memory()
        self.assertEqual(memory.get_session_messages(db.DEFAULT_SESSION), [])
        self.assertEqual(memory.list_memory_facts(), [])

        restored_target = Path(self.temp.name) / "restored" / "neuraxai.db"
        db.restore_database(backup_path, restored_target)
        with closing(db.connect(restored_target)) as conn:
            msgs = conn.execute(
                "SELECT content FROM messages WHERE session_id = ?", (session_id,)
            ).fetchall()
            facts = conn.execute("SELECT key, value FROM facts").fetchall()
        self.assertEqual(msgs, [("remember recovery drill",)])
        self.assertIn(("projects", '["NeuraXAi WAL"]'), facts)

    def test_restore_rejects_missing_or_corrupt_backup(self):
        missing = Path(self.temp.name) / "missing.db"
        with self.assertRaisesRegex(ValueError, "not found"):
            db.restore_database(missing, self.db_file)

        corrupt = Path(self.temp.name) / "corrupt.db"
        corrupt.write_bytes(b"not a sqlite database")
        with self.assertRaises(sqlite3.DatabaseError):
            db.restore_database(corrupt, self.db_file)


if __name__ == "__main__":
    unittest.main()
