"""Tests for Stage 12 safety hardening: kill-switch, dry-run, undo journal, redaction, and secrets."""

import os
import tempfile
import unittest
from unittest.mock import patch

import app as neurax_app
from core import config
from safety import kill_switch
from safety.audit import AuditLog
from safety.journal import UndoJournal
from safety.policy import SafetyTier
from safety.secrets import get_secret, mask_secret
from tools.executor import ToolExecutor
from tools.registry import Tool, ToolRegistry


def _echo_handler(text):
    return f"ran:{text}"


class SafetyHardeningTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._data_patch = patch.object(config, "DATA_DIR", self.tmp.name)
        self._data_patch.start()
        kill_switch.reset()
        self.client = neurax_app.app.test_client()

    def tearDown(self):
        kill_switch.reset()
        self._data_patch.stop()
        self.tmp.cleanup()

    def test_audit_log_redacts_sensitive_keys(self):
        log = AuditLog()
        record = log.write(
            tool="cloud_call",
            arguments={"api_key": "sk-secret-1234", "nested": {"token": "abc", "query": "hi"}},
            outcome="success",
        )
        self.assertEqual(record["arguments"]["api_key"], "[REDACTED]")
        self.assertEqual(record["arguments"]["nested"]["token"], "[REDACTED]")
        self.assertEqual(record["arguments"]["nested"]["query"], "hi")

    def test_kill_switch_blocks_tool_execution_until_reset(self):
        registry = ToolRegistry()
        registry.register(Tool("echo", "Echo.", {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}, SafetyTier.T0, _echo_handler))
        executor = ToolExecutor(registry)

        kill_switch.activate("test stop")
        blocked = executor.execute("echo", {"text": "hi"})
        self.assertFalse(blocked.ok)
        self.assertIn("emergency stop", blocked.error)

        kill_switch.reset()
        resumed = executor.execute("echo", {"text": "hi"})
        self.assertTrue(resumed.ok)
        self.assertEqual(resumed.output, "ran:hi")

    def test_dry_run_validates_and_audits_without_executing_handler(self):
        registry = ToolRegistry()
        registry.register(Tool("echo", "Echo.", {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}, SafetyTier.T1, _echo_handler))
        executor = ToolExecutor(registry)

        result = executor.execute("echo", {"text": "preview"}, dry_run=True)
        self.assertTrue(result.ok)
        self.assertTrue(result.output["dry_run"])
        self.assertEqual(result.output["tool"], "echo")
        self.assertEqual(AuditLog().read()[-1]["outcome"], "dry_run")

    def test_undo_journal_records_and_rolls_back_last_action(self):
        journal = UndoJournal()
        journal.record(tool="rename", description="Renamed note", undo_action="restore_name", payload={"old": "a.txt"})
        restored = []
        undone = journal.undo_last({"restore_name": lambda p: restored.append(p["old"])})
        self.assertIsNotNone(undone)
        self.assertTrue(undone["undone"])
        self.assertEqual(restored, ["a.txt"])
        self.assertIsNone(journal.undo_last({"restore_name": lambda p: restored.append(p["old"])}))

    def test_secret_lookup_and_masking(self):
        with patch.dict(os.environ, {"NEURAXAI_SECRET_DEMO": "sk-12345678"}):
            self.assertEqual(get_secret("demo"), "sk-12345678")
            self.assertEqual(mask_secret(get_secret("demo")), "***5678")
        self.assertIsNone(get_secret("missing_key"))

    def test_safety_routes_toggle_kill_switch_and_read_journal(self):
        s1 = self.client.get("/safety/status").get_json()
        self.assertFalse(s1["kill_switch"]["active"])

        stopped = self.client.post("/safety/emergency-stop", json={"reason": "user panic"}).get_json()
        self.assertTrue(stopped["kill_switch"]["active"])
        self.assertEqual(stopped["kill_switch"]["reason"], "user panic")

        resumed = self.client.post("/safety/resume").get_json()
        self.assertFalse(resumed["kill_switch"]["active"])

        journal = self.client.get("/safety/journal")
        self.assertEqual(journal.status_code, 200)
        self.assertEqual(journal.get_json()["entries"], [])


if __name__ == "__main__":
    unittest.main()
