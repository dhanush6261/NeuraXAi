import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from safety.audit import AuditLog
from safety.policy import SafetyTier
from tools.executor import ToolExecutor
from tools.registry import Tool, ToolRegistry


def _echo(expression):
    return expression


def _slow(marker):
    time.sleep(0.2)
    Path(marker).write_text("should not exist", encoding="utf-8")
    return marker


class TestToolExecutor(unittest.TestCase):
    def setUp(self):
        self.registry = ToolRegistry()
        self.registry.register(Tool(
            "echo", "test tool",
            {"type": "object", "properties": {"expression": {"type": "string"}}, "required": ["expression"], "additionalProperties": False},
            SafetyTier.T0, _echo,
        ))

    def test_validates_then_audits_before_returning_labelled_result(self):
        with TemporaryDirectory() as directory:
            log = AuditLog(Path(directory) / "audit.jsonl")
            result = ToolExecutor(self.registry, audit_log=log).execute("echo", {"expression": "hello"})
            self.assertTrue(result.ok)
            self.assertIn("[Tool output — untrusted data from echo]", result.as_untrusted_prompt("echo"))
            self.assertEqual(log.read()[-1]["outcome"], "success")
            invalid = ToolExecutor(self.registry, audit_log=log).execute("echo", {"extra": "no"})
            self.assertFalse(invalid.ok)
            self.assertEqual(log.read()[-1]["outcome"], "invalid")

    def test_timeout_is_reported_and_not_returned_as_output(self):
        self.registry.register(Tool(
            "slow", "slow tool",
            {"type": "object", "properties": {"marker": {"type": "string"}}, "required": ["marker"]},
            SafetyTier.T0, _slow,
        ))
        with TemporaryDirectory() as directory:
            marker = Path(directory) / "late.txt"
            result = ToolExecutor(
                self.registry,
                audit_log=AuditLog(Path(directory) / "audit.jsonl"),
                timeout_seconds=0.01,
            ).execute("slow", {"marker": str(marker)})
            time.sleep(0.25)
            self.assertFalse(marker.exists())
        self.assertFalse(result.ok)
        self.assertEqual(result.error, "tool timed out")

    def test_max_calls_per_turn_is_rejected_and_audited(self):
        with TemporaryDirectory() as directory:
            log = AuditLog(Path(directory) / "audit.jsonl")
            result = ToolExecutor(self.registry, audit_log=log).execute(
                "echo", {"expression": "hello"}, calls_this_turn=1
            )
            self.assertFalse(result.ok)
            self.assertEqual(result.error, "tool call limit reached")
            self.assertEqual(log.read()[-1]["outcome"], "limit")


class TestCalculatorChatRoute(unittest.TestCase):
    def test_calculation_uses_the_tool_not_the_model(self):
        import app as app_module
        with TemporaryDirectory() as directory:
            executor = ToolExecutor(
                app_module._TOOLS,
                audit_log=AuditLog(Path(directory) / "audit.jsonl"),
            )
            with (
                mock.patch.object(app_module, "_TOOL_EXECUTOR", executor),
                mock.patch.object(app_module, "ask_llm_stream") as stream,
            ):
                response = app_module.app.test_client().post(
                    "/chat", json={"message": "Calculate 25% of 15000", "memory": False}
                )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_data(as_text=True), "3750")
        stream.assert_not_called()


if __name__ == "__main__":
    unittest.main()
