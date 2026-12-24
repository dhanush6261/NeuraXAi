"""Tests for Stage 14 bounded multi-step AI agent workflows."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import app as neurax_app
from core import config
from core.workflows import create_workflow, run_workflow
from safety import kill_switch
from safety.approval import ApprovalGate
from safety.policy import SafetyTier
from tools.executor import ToolExecutor
from tools.registry import Tool, ToolRegistry


def _step_a():
    return "a_ok"


def _step_b():
    return "b_ok"


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._data_patch = patch.object(config, "DATA_DIR", self.tmp.name)
        self._db_patch = patch("core.memory.db_path", return_value=str(Path(self.tmp.name) / "test.db"))
        self._data_patch.start()
        self._db_patch.start()
        kill_switch.reset()
        self.client = neurax_app.app.test_client()

    def tearDown(self):
        kill_switch.reset()
        self._db_patch.stop()
        self._data_patch.stop()
        self.tmp.cleanup()

    def test_create_workflow_enforces_step_budget_and_persists(self):
        with self.assertRaises(ValueError):
            create_workflow("", [{"tool": "calculator", "arguments": {"expression": "1+1"}}])
        with self.assertRaises(ValueError):
            create_workflow(
                "too many",
                [{"tool": "calculator", "arguments": {"expression": "1+1"}}] * 3,
                max_steps=2,
            )

        wf = create_workflow(
            "Calculate and count",
            [
                {"tool": "calculator", "arguments": {"expression": "2+3"}},
                {"tool": "count_text", "arguments": {"text": "hello world"}},
            ],
            max_steps=5,
        )
        self.assertEqual(wf["status"], "pending")
        self.assertEqual(len(wf["steps"]), 2)

    def test_run_workflow_executes_steps_and_pauses_on_t2_approval(self):
        registry = ToolRegistry()
        registry.register(Tool("step_a", "Step A", {"type": "object", "properties": {}}, SafetyTier.T0, _step_a))
        registry.register(Tool("step_b", "Step B", {"type": "object", "properties": {}}, SafetyTier.T2, _step_b))
        executor = ToolExecutor(registry, timeout_seconds=10.0)

        wf = create_workflow(
            "Two step approval flow",
            [{"tool": "step_a", "arguments": {}}, {"tool": "step_b", "arguments": {}}],
        )
        paused = run_workflow(wf["id"], executor=executor)
        self.assertEqual(paused["status"], "awaiting_approval")
        self.assertEqual(paused["current_step"], 1)
        self.assertEqual(paused["steps"][0]["output"], "a_ok")

        gate = ApprovalGate()
        token = gate.request("step_b", {})
        gate.approve(token)
        resumed = run_workflow(
            wf["id"],
            executor=executor,
            approval_tokens={"1": token},
            approval_gate=gate,
        )
        self.assertEqual(resumed["status"], "completed")
        self.assertEqual(resumed["steps"][1]["output"], "b_ok")

    def test_run_workflow_aborts_on_kill_switch(self):
        wf = create_workflow("Calc", [{"tool": "calculator", "arguments": {"expression": "4*5"}}])
        kill_switch.activate("abort test")
        aborted = run_workflow(wf["id"], executor=neurax_app._TOOL_EXECUTOR)
        self.assertEqual(aborted["status"], "aborted")

    def test_workflow_flask_routes_end_to_end(self):
        created = self.client.post(
            "/workflows",
            json={
                "goal": "Quick math",
                "steps": [{"tool": "calculator", "arguments": {"expression": "10*3"}}],
            },
        )
        self.assertEqual(created.status_code, 201)
        wf_id = created.get_json()["workflow"]["id"]

        ran = self.client.post(f"/workflows/{wf_id}/run", json={})
        self.assertEqual(ran.status_code, 200)
        wf = ran.get_json()["workflow"]
        self.assertEqual(wf["status"], "completed")
        self.assertEqual(wf["steps"][0]["output"], 30)

        listed = self.client.get("/workflows")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.get_json()["workflows"]), 1)

        wf2 = self.client.post(
            "/workflows",
            json={"goal": "Abortable", "steps": [{"tool": "calculator", "arguments": {"expression": "1+1"}}]},
        ).get_json()["workflow"]
        aborted = self.client.post(f"/workflows/{wf2['id']}/abort")
        self.assertEqual(aborted.status_code, 200)
        self.assertEqual(aborted.get_json()["workflow"]["status"], "aborted")


if __name__ == "__main__":
    unittest.main()
