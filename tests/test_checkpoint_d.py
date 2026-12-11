"""End-to-end regression evidence for the Stage 7 release checkpoint."""

import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from core import config
from safety.audit import AuditLog
from safety.policy import SafetyTier
from tools.executor import ToolExecutor
from tools.registry import Tool, ToolRegistry


class TestCheckpointDToolCommands(unittest.TestCase):
    def test_stage_seven_examples_use_tools_and_are_audited(self):
        import app as app_module

        examples = {
            "Calculate 25% of 15000": lambda text: self.assertEqual(text, "3750"),
            "What is the date": lambda text: self.assertRegex(text, r"^\d{4}-\d{2}-\d{2}$"),
            "What time is it in London": lambda text: self.assertRegex(text, r"^\d{2}:\d{2}$"),
            "Convert 10 km to miles": lambda text: self.assertIn("6.21371", text),
            "Show my laptop RAM": lambda text: self.assertIn("RAM:", text),
            "Show files in approved folder": lambda text: self.assertIn("checkpoint.txt", text),
            "Count words in one two three": lambda text: self.assertIn("'words': 3", text),
        }
        expected_tools = {
            "calculator", "date", "time", "convert", "system_info", "list_files", "count_text"
        }

        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "checkpoint.txt").write_text("safe", encoding="utf-8")
            audit = AuditLog(Path(directory) / "audit.jsonl")
            executor = ToolExecutor(app_module._TOOLS, audit_log=audit)
            with (
                mock.patch.object(config, "DATA_DIR", directory),
                mock.patch.dict(os.environ, {"NEURAXAI_DATA_DIR": directory}),
                mock.patch.object(app_module, "_TOOL_EXECUTOR", executor),
                mock.patch.object(app_module, "ask_llm_stream") as stream,
            ):
                client = app_module.app.test_client()
                for message, verify in examples.items():
                    response = client.post("/chat", json={"message": message, "memory": False})
                    self.assertEqual(response.status_code, 200, message)
                    verify(response.get_data(as_text=True))

            stream.assert_not_called()
            successful_tools = {
                record["tool"] for record in audit.read() if record["outcome"] == "success"
            }
            self.assertEqual(successful_tools, expected_tools)


class TestCheckpointDPolicyEnforcement(unittest.TestCase):
    def test_executor_blocks_t3_before_running_and_audits_decision(self):
        registry = ToolRegistry()
        registry.register(Tool(
            "blocked_action", "never run", {"type": "object", "properties": {}}, SafetyTier.T3,
            lambda: (_ for _ in ()).throw(AssertionError("T3 handler must not run")),
        ))
        with tempfile.TemporaryDirectory() as directory:
            audit = AuditLog(Path(directory) / "audit.jsonl")
            result = ToolExecutor(registry, audit_log=audit).execute("blocked_action", {})
            outcome = audit.read()[-1]["outcome"]

        self.assertFalse(result.ok)
        self.assertEqual(result.error, "T3 actions are always blocked")
        self.assertEqual(outcome, "blocked")


if __name__ == "__main__":
    unittest.main()
