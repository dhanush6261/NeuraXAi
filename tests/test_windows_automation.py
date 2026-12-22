"""Tests for Stage 13 opt-in, allowlisted Windows automation tools."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import app as neurax_app
from core import config
from safety import kill_switch
from safety.approval import ApprovalGate
from safety.journal import UndoJournal
from safety.policy import SafetyTier
from tools.windows_automation import create_note, launch_app, list_allowed_apps


class WindowsAutomationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._data_patch = patch.object(config, "DATA_DIR", self.tmp.name)
        self._data_patch.start()
        kill_switch.reset()

    def tearDown(self):
        kill_switch.reset()
        self._data_patch.stop()
        self.tmp.cleanup()

    def test_tools_are_registered_with_expected_safety_tiers(self):
        self.assertEqual(neurax_app._TOOLS.get("list_allowed_apps").tier, SafetyTier.T0)
        self.assertEqual(neurax_app._TOOLS.get("launch_app").tier, SafetyTier.T2)
        self.assertEqual(neurax_app._TOOLS.get("create_note").tier, SafetyTier.T2)
        self.assertIn("notepad", list_allowed_apps())

    def test_t2_automation_requires_explicit_approval_in_executor(self):
        unapproved = neurax_app._TOOL_EXECUTOR.execute("launch_app", {"app_name": "notepad"})
        self.assertFalse(unapproved.ok)
        self.assertIn("approval", unapproved.error.lower())

        gate = ApprovalGate()
        token = gate.request("create_note", {"filename": "todo", "content": "buy milk"})
        gate.approve(token)
        with (
            patch.object(config, "AUTOMATION_ENABLED", True),
            patch.dict(
                os.environ,
                {"NEURAXAI_AUTOMATION_ENABLED": "true", "NEURAXAI_DATA_DIR": self.tmp.name},
            ),
        ):
            approved = neurax_app._TOOL_EXECUTOR.execute(
                "create_note",
                {"filename": "todo", "content": "buy milk"},
                approval_token=token,
                approval_gate=gate,
            )
        self.assertTrue(approved.ok)
        self.assertIn("todo.txt", str(approved.output))

    def test_launch_app_enforces_opt_in_kill_switch_and_allowlist(self):
        with patch.object(config, "AUTOMATION_ENABLED", False):
            with self.assertRaises(PermissionError):
                launch_app("notepad")

        with patch.object(config, "AUTOMATION_ENABLED", True):
            kill_switch.activate("stop")
            with self.assertRaises(PermissionError):
                launch_app("notepad")
            kill_switch.reset()

            for blocked in ("powershell", "cmd", "../evil.exe"):
                with self.assertRaises(ValueError):
                    launch_app(blocked)

            with patch("tools.windows_automation.subprocess.Popen") as popen:
                msg = launch_app("notepad")
                self.assertEqual(msg, "Launched notepad")
                popen.assert_called_once_with(["notepad.exe"], shell=False)
                entries = UndoJournal().read()
                self.assertEqual(entries[-1]["tool"], "launch_app")

    def test_create_note_rejects_escape_and_records_undo(self):
        with patch.object(config, "AUTOMATION_ENABLED", True):
            with self.assertRaises(ValueError):
                create_note("../escape.txt", "bad")
            out = create_note("meeting", "Stage 13 notes")
            self.assertEqual(out, "Saved note: meeting.txt")
            saved = Path(self.tmp.name) / "notes" / "meeting.txt"
            self.assertEqual(saved.read_text(encoding="utf-8"), "Stage 13 notes")
            self.assertEqual(UndoJournal().read()[-1]["undo_action"], "restore_note")


if __name__ == "__main__":
    unittest.main()
