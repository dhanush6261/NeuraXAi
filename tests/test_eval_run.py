import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app as app_module
from core import config, memory
from core.llm import OllamaError
from eval import run as eval_run

PROMPTS = [
    {"category": "identity", "prompt": "Who are you?", "checks": [{"kind": "contains", "value": "NeuraXAi"}]},
    {"category": "english", "prompt": "What is SQLite?", "checks": [{"kind": "contains", "value": "SQLite"}]},
    {"category": "english", "prompt": "What is Flask?", "checks": [{"kind": "contains", "value": "Flask"}]},
]


class TestEvalRunner(unittest.TestCase):
    def test_prompts_go_through_the_app_with_memory_untouched(self):
        seen = []

        def fake_model(messages):
            seen.append((messages, config.MODEL, config.TEMPERATURE))
            return iter(["SQLite is a small database."])

        real_memory_file = memory.MEMORY_FILE
        with mock.patch.object(app_module, "ask_llm_stream", side_effect=fake_model), \
                mock.patch.object(memory, "save_message") as save:
            records = eval_run.run("test-model:1b", prompts=PROMPTS[:2])

        identity, sqlite = records
        # "Who are you?" is answered by the app's own identity shortcut.
        self.assertTrue(identity["passed"])
        self.assertIn("NeuraXAi", identity["response"])
        # Model prompts carry the app's system prompt, the model tag and temperature 0.
        messages, model, temperature = seen[0]
        self.assertEqual(messages[0]["role"], "system")
        self.assertIn("LANGUAGE RULE", messages[0]["content"])
        self.assertEqual((model, temperature), ("test-model:1b", 0.0))
        self.assertTrue(sqlite["passed"])
        save.assert_not_called()  # memory is off
        self.assertEqual(memory.MEMORY_FILE, real_memory_file)

    def test_a_failed_prompt_is_recorded_and_the_run_continues(self):
        answers = iter([OllamaError("Ollama timed out while streaming a reply."), ["Flask is a web framework."]])

        def flaky_model(messages):
            # Like the real ask_llm_stream: a generator that raises when read.
            answer = next(answers)
            if isinstance(answer, Exception):
                raise answer
            yield from answer

        with mock.patch.object(app_module, "ask_llm_stream", side_effect=flaky_model):
            records = eval_run.run("m", prompts=PROMPTS[1:])

        failed, ok = records
        self.assertFalse(failed["passed"])
        self.assertEqual(failed["error"], "Ollama timed out while streaming a reply.")
        self.assertTrue(ok["passed"])

        summary = eval_run.summarize(records)
        self.assertEqual(summary["english"]["pass_rate"], 0.5)
        self.assertEqual(summary["english"]["errors"], 1)
        self.assertIn("median_latency", summary["overall"])

    def test_results_and_baseline_files(self):
        records = [{"category": "english", "passed": True, "error": None, "latency_seconds": 0.5}]
        with tempfile.TemporaryDirectory() as out:
            path, _ = eval_run.save("qwen3.5:4b", records, Path(out))
            self.assertRegex(path.name, r"^qwen3\.5-4b-\d{8}-\d{6}\.json$")
            path, summary = eval_run.save("qwen3.5:4b", records, Path(out), baseline=True)
            self.assertEqual(path.name, "baseline-qwen3.5-4b.json")
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved["model"], "qwen3.5:4b")
            self.assertEqual(saved["summary"]["overall"]["pass_rate"], 1.0)
            self.assertFalse(saved["routing_enabled"])
            path, _ = eval_run.save("qwen3.5:4b", records, Path(out), baseline=True, routing=True)
            self.assertEqual(path.name, "baseline-qwen3.5-4b-routing.json")

    def test_routing_flag_is_active_during_the_run(self):
        seen = []

        def fake_model(messages, **_kwargs):
            seen.append(config.ROUTING_ENABLED)
            return iter(["SQLite is a small database."])

        selection = {"name": "qwen3.5:4b", "context_tokens": 4096, "options": {"num_ctx": 4096, "temperature": 0.0}}
        with mock.patch.object(app_module, "list_models", return_value=[{"name": "qwen3.5:4b"}]), \
                mock.patch.object(app_module, "resolve_model", return_value=selection), \
                mock.patch.object(app_module, "ask_llm_stream", side_effect=fake_model):
            records = eval_run.run("qwen3.5:4b", prompts=[PROMPTS[1]], routing=True)

        self.assertTrue(records[0]["passed"])
        self.assertEqual(seen, [True])

    def test_baseline_is_rejected_when_a_prompt_has_a_model_error(self):
        records = [
            {"category": "english", "passed": False, "error": "Ollama is not reachable", "latency_seconds": 0.5}
        ]
        self.assertFalse(eval_run.can_save_baseline(records))
        with tempfile.TemporaryDirectory() as out, mock.patch.object(eval_run, "run", return_value=records):
            target = Path(out) / "results"
            with self.assertRaises(SystemExit):
                eval_run.main(["--model", "offline-model", "--baseline", "--out", str(target)])
            self.assertFalse(target.exists())

    def test_tool_selection_records_expected_registered_tool(self):
        tool_prompts = [
            {"prompt": "calculate 2+2", "tool": "calculator"},
            {"prompt": "what time is it", "tool": "time"},
        ]
        replies = iter([
            '{"tool":"calculator","arguments":{"expression":"2+2"}}',
            '{"tool":"time","arguments":{}}',
        ])
        with mock.patch("core.llm.ask_llm", side_effect=lambda *args, **kwargs: next(replies)):
            records = eval_run.run_tool_selection("test-model", prompts=tool_prompts)

        self.assertEqual([record["selected_tool"] for record in records], ["calculator", "time"])
        self.assertTrue(all(record["passed"] for record in records))

    def test_tool_selection_result_is_labeled_and_saved(self):
        records = [{"category": "tool_selection", "passed": True, "error": None, "latency_seconds": 0.2}]
        with tempfile.TemporaryDirectory() as out:
            path, _ = eval_run.save("model", records, Path(out), tool_selection=True)
            self.assertRegex(path.name, r"^model-tools-\d{8}-\d{6}\.json$")
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(saved["tool_selection"])


if __name__ == "__main__":
    unittest.main()
