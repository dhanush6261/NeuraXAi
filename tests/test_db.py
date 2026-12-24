import json
import shutil
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

from core import db, memory


FIXTURE = Path(__file__).parent / "fixtures" / "memory_v1.json"


class TestDatabase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.legacy = Path(temp.name) / "memory.json"
        self.backup = self.legacy.with_suffix(".json.bak")
        patcher = mock.patch.object(memory, "MEMORY_FILE", str(self.legacy))
        patcher.start()
        self.addCleanup(patcher.stop)

    def row_counts(self):
        with closing(sqlite3.connect(memory.db_path())) as conn:
            return (
                conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0],
                conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0],
                conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0],
            )

    def test_fresh_start_creates_schema_and_default_session(self):
        self.assertFalse(Path(memory.db_path()).exists())
        self.assertEqual(memory.get_history(), "")
        self.assertTrue(Path(memory.db_path()).is_file())

        with closing(db.connect(memory.db_path())) as conn:
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone(), (7,))
            self.assertEqual(conn.execute("PRAGMA foreign_keys").fetchone(), (1,))
            tables = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
            self.assertTrue(
                {"sessions", "messages", "facts", "metadata", "workflows", "users", "user_facts"}
                <= {name for (name,) in tables}
            )
            self.assertEqual(conn.execute("SELECT id, title FROM sessions").fetchall(), [(1, "Default")])

    def test_import_preserves_full_history_facts_and_original_bytes(self):
        shutil.copyfile(FIXTURE, self.legacy)
        source = json.loads(FIXTURE.read_text(encoding="utf-8"))
        expected_history = "\n".join(
            f"{message['role'].capitalize()}: {message['content']}"
            for message in source["history"][-10:]
        )

        self.assertEqual(memory.load_memory(), source)
        self.assertEqual(memory.get_user_name(), "రవి కుమార్")
        self.assertEqual(memory.get_history(), expected_history)
        self.assertFalse(self.legacy.exists())
        self.assertEqual(self.backup.read_bytes(), FIXTURE.read_bytes())

    def test_import_preserves_all_json_fact_types(self):
        source = {
            "facts": {
                "text": "hello",
                "number": 3,
                "boolean": True,
                "nothing": None,
                "list": ["Python", "Flask"],
                "object": {"goal": "AI Engineer"},
            },
            "history": [],
        }
        self.legacy.write_text(json.dumps(source), encoding="utf-8")

        self.assertEqual(memory.load_memory(), source)
        self.assertEqual(self.backup.read_text(encoding="utf-8"), json.dumps(source))

    def test_import_runs_only_once(self):
        shutil.copyfile(FIXTURE, self.legacy)
        original = memory.load_memory()
        self.assertEqual(self.row_counts(), (1, 12, 2))

        shutil.copyfile(FIXTURE, self.legacy)
        memory.get_history()
        self.assertEqual(memory.load_memory(), original)
        self.assertEqual(self.row_counts(), (1, 12, 2))
        self.assertEqual(self.legacy.read_bytes(), FIXTURE.read_bytes())

    def test_corrupt_legacy_is_backed_up_without_importing_rows(self):
        raw = b'{"history": ['
        self.legacy.write_bytes(raw)

        self.assertEqual(memory.load_memory(), {"facts": {}, "history": []})
        self.assertEqual(self.row_counts(), (1, 0, 0))
        self.assertFalse(self.legacy.exists())
        self.assertFalse(self.backup.exists())
        [corrupt] = self.legacy.parent.glob("memory.json.corrupt-*")
        self.assertEqual(corrupt.read_bytes(), raw)

    def test_saving_name_twice_updates_one_fact(self):
        memory.save_user_name("Ravi")
        memory.save_user_name(" Alex ")

        self.assertEqual(memory.get_user_name(), "Alex")
        self.assertEqual(memory.load_memory()["facts"], {"user_name": "Alex"})
        self.assertEqual(self.row_counts(), (1, 0, 1))

    def test_failed_import_rolls_back_schema_and_keeps_legacy_for_retry(self):
        shutil.copyfile(FIXTURE, self.legacy)
        with mock.patch.object(db.json, "dumps", side_effect=ValueError("serialization failed")):
            with self.assertRaisesRegex(ValueError, "serialization failed"):
                memory.load_memory()

        with closing(sqlite3.connect(memory.db_path())) as conn:
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone(), (0,))
            self.assertEqual(conn.execute("SELECT name FROM sqlite_master").fetchall(), [])
        self.assertEqual(self.legacy.read_bytes(), FIXTURE.read_bytes())
        self.assertFalse(self.backup.exists())

        self.assertEqual(len(memory.load_memory()["history"]), 12)
        self.assertEqual(self.backup.read_bytes(), FIXTURE.read_bytes())

    def test_backup_rename_is_retried_after_a_temporary_failure(self):
        shutil.copyfile(FIXTURE, self.legacy)
        with mock.patch.object(db.os, "replace", side_effect=OSError("file is locked")) as rename:
            with self.assertLogs("core.db", level="WARNING") as logs:
                memory.get_history()

        rename.assert_called_once_with(str(self.legacy), str(self.backup))
        self.assertIn("file is locked", logs.output[0])
        self.assertTrue(self.legacy.exists())
        self.assertFalse(self.backup.exists())
        self.assertEqual(self.row_counts(), (1, 12, 2))

        memory.get_history()
        self.assertFalse(self.legacy.exists())
        self.assertEqual(self.backup.read_bytes(), FIXTURE.read_bytes())


    def test_missing_pending_backup_is_cleared_without_repeated_retries(self):
        shutil.copyfile(FIXTURE, self.legacy)
        with mock.patch.object(db.os, "replace", side_effect=OSError("file is locked")):
            with self.assertLogs("core.db", level="WARNING"):
                memory.get_history()

        self.legacy.unlink()
        with self.assertLogs("core.db", level="WARNING") as logs:
            memory.get_history()
        self.assertIn("missing before backup", logs.output[0])

        with closing(sqlite3.connect(memory.db_path())) as conn:
            row = conn.execute(
                "SELECT value FROM metadata WHERE key = ?", (db._BACKUP_PENDING_KEY,)
            ).fetchone()
        self.assertIsNone(row)

        with mock.patch.object(db.os, "replace") as rename:
            memory.get_history()
        rename.assert_not_called()


if __name__ == "__main__":
    unittest.main()
