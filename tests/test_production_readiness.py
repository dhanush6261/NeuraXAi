"""Stage 20 production readiness tests: backup/restore drill, opt-in security gates, and local binding."""

from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch

import app as neurax_app
from core import backup, config, db, memory, workflows
from safety.audit import AuditLog
from safety.net import validate_public_url
from safety.paths import UnsafePath, allowed_path


class ProductionReadinessTests(unittest.TestCase):
    def test_backup_and_fresh_restore_drill_preserves_data(self):
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as dst_dir:
            src_db = str(Path(src_dir) / "src.db")
            dst_db = str(Path(dst_dir) / "restored.db")
            with (
                patch.object(config, "DATA_DIR", src_dir),
                patch.object(memory, "db_path", return_value=src_db),
            ):
                sid = memory.create_session("Drill Chat")["id"]
                memory.save_message("user", "Remember my goal is v1.0.0", session_id=sid)
                memory.add_fact("goals", "ship v1.0.0")
                workflows.create_workflow(
                    "Drill workflow",
                    [{"tool": "calculator", "arguments": {"expression": "2+2"}}],
                )
                exported = backup.export_memory()

                # Hot SQLite backup into fresh directory and verify restore timing.
                t0 = time.perf_counter()
                with closing(db.connect(src_db)) as src_conn, closing(sqlite3.connect(dst_db)) as dst_conn:
                    src_conn.backup(dst_conn)
                restore_ms = (time.perf_counter() - t0) * 1000.0
                self.assertLess(restore_ms, 5000.0)

            with (
                patch.object(config, "DATA_DIR", dst_dir),
                patch.object(memory, "db_path", return_value=dst_db),
            ):
                with closing(db.connect(dst_db)) as conn:
                    self.assertEqual(conn.execute("PRAGMA user_version").fetchone(), (8,))
                self.assertIn("Remember my goal is v1.0.0", memory.get_history(session_id=sid))
                self.assertEqual(memory.get_facts().get("goals"), ["ship v1.0.0"])
                self.assertEqual(len(workflows.list_workflows()), 1)
                self.assertGreaterEqual(len(exported.get("sessions", [])), 1)

    def test_security_defaults_and_boundaries_hold(self):
        # All external/privileged capabilities must default to opt-in (False).
        self.assertFalse(config.WEB_ENABLED)
        self.assertFalse(config.AUTOMATION_ENABLED)
        self.assertFalse(config.MCP_ENABLED)
        self.assertFalse(config.CLOUD_ENABLED)
        self.assertFalse(config.DEBUG)

        # Path traversal & SSRF protections must block escapes.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(UnsafePath):
                allowed_path(root / ".." / "escape.txt", [root])
            with self.assertRaises(ValueError):
                validate_public_url("http://127.0.0.1:5000/audit")

            rec = AuditLog(Path(tmp) / "audit.jsonl").write(
                tool="prod_check",
                arguments={"token": "secret-xyz", "safe": "ok"},
                outcome="allowed",
            )
            self.assertEqual(rec["arguments"]["token"], "[REDACTED]")
            self.assertEqual(rec["arguments"]["safe"], "ok")

        # Root app keeps local-only 127.0.0.1 default binding.
        self.assertIn("127.0.0.1", neurax_app.serve.__code__.co_consts)


if __name__ == "__main__":
    unittest.main()
