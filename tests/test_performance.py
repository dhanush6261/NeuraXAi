"""Tests for Stage 19 metrics percentiles, fastest-model recommendation, and benchmark runner."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from core import memory
from engines.metrics import detailed_model_stats, recommend_fastest_model, record_request
from eval.benchmark import run_local_benchmark


class PerformanceOptimizationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._db_patch = patch.object(memory, "db_path", return_value=str(Path(self.tmp.name) / "mem.db"))
        self._db_patch.start()

    def tearDown(self):
        self._db_patch.stop()
        self.tmp.cleanup()

    def test_model_stats_computes_p95_success_rate_and_fastest_model(self):
        for ms in (100.0, 200.0, 300.0, 400.0, 1000.0):
            record_request("fast-model", 20.0, ms, 25.0, True)
        for ms in (800.0, 900.0, 1000.0):
            record_request("slow-model", 50.0, ms, 12.0, True)
        record_request("flaky-model", 10.0, 50.0, 40.0, True)
        record_request("flaky-model", None, 60.0, None, False)

        stats = {row["model"]: row for row in detailed_model_stats()}
        self.assertEqual(stats["fast-model"]["success_rate"], 1.0)
        self.assertEqual(stats["fast-model"]["p95_total_ms"], 1000.0)
        self.assertEqual(stats["flaky-model"]["success_rate"], 0.5)
        self.assertEqual(recommend_fastest_model(list(stats.values())), "fast-model")

    def test_local_benchmark_runner_produces_p50_and_p95_metrics(self):
        report_file = Path(self.tmp.name) / "bench.json"
        report = run_local_benchmark(iterations=5, save_path=report_file)
        self.assertEqual(report["safety_status_route"]["samples"], 5)
        self.assertGreaterEqual(report["safety_status_route"]["p95_ms"], report["safety_status_route"]["p50_ms"])
        self.assertEqual(report["rag_fts5_search"]["samples"], 5)
        self.assertTrue(report_file.is_file())


if __name__ == "__main__":
    unittest.main()
