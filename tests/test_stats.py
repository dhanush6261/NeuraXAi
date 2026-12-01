import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

import app as app_module
from core import config, memory
from engines import metrics
from engines.base import EngineError
from engines.ollama_engine import OllamaEngine


class TestPerformanceStats(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        path = Path(self.temp.name) / "memory.json"
        patcher = mock.patch.object(memory, "MEMORY_FILE", str(path))
        patcher.start()
        self.addCleanup(patcher.stop)
        data_patcher = mock.patch.object(config, "DATA_DIR", self.temp.name)
        data_patcher.start()
        self.addCleanup(data_patcher.stop)

    def test_recording_contains_only_aggregate_fields(self):
        metrics.record_request("phi3:mini", 10.0, 20.0, 50.0, True)
        with closing(sqlite3.connect(metrics.stats_db_path())) as conn:
            columns = [row[1] for row in conn.execute("PRAGMA table_info(request_stats)")]
            row = conn.execute("SELECT model, first_token_ms, total_ms, tokens_per_second, success FROM request_stats").fetchone()
        self.assertEqual(columns, ["id", "model", "first_token_ms", "total_ms", "tokens_per_second", "success", "created_at"])
        self.assertEqual(row, ("phi3:mini", 10.0, 20.0, 50.0, 1))

    def test_stats_reports_per_model_medians_and_failures(self):
        metrics.record_request("phi3:mini", 10, 20, 5, True)
        metrics.record_request("phi3:mini", 30, 40, 15, True)
        metrics.record_request("phi3:mini", None, 8, None, False)
        self.assertEqual(metrics.model_stats(), [{
            "model": "phi3:mini", "requests": 3, "successes": 2, "failures": 1,
            "median_first_token_ms": 20.0, "median_total_ms": 30.0,
            "median_tokens_per_second": 10.0,
        }])

    def test_ollama_final_stats_produce_tokens_per_second(self):
        captured = {}
        OllamaEngine._save_stream_metrics(
            {"eval_count": 12, "eval_duration": 2_000_000_000}, captured
        )
        self.assertEqual(captured["output_tokens"], 12)
        self.assertEqual(captured["tokens_per_second"], 6.0)

    def test_chat_success_and_first_token_failure_are_recorded(self):
        client = app_module.app.test_client()
        with mock.patch.object(app_module, "ask_llm_stream", return_value=iter(["ok"])):
            response = client.post("/chat", json={"message": "Explain Python", "memory": False})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_data(as_text=True), "ok")
        with mock.patch.object(app_module, "ask_llm_stream", side_effect=EngineError("offline")):
            response = client.post("/chat", json={"message": "Explain Flask", "memory": False})
            self.assertEqual(response.status_code, 503)
        summary = client.get("/stats").get_json()["models"]
        self.assertEqual(summary[0]["requests"], 2)
        self.assertEqual(summary[0]["successes"], 1)
        self.assertEqual(summary[0]["failures"], 1)

    def test_stats_file_follows_the_memory_folder(self):
        # Tests and eval runs redirect memory storage; stats must follow it
        # instead of landing in the real data folder.
        with tempfile.TemporaryDirectory() as other, \
                mock.patch.object(memory, "MEMORY_FILE", str(Path(other) / "memory.json")):
            self.assertEqual(Path(metrics.stats_db_path()).parent, Path(other))
            metrics.record_request("phi3:mini", 1.0, 2.0, None, True)
            self.assertTrue((Path(other) / "neuraxai-stats.db").exists())


if __name__ == "__main__":
    unittest.main()
