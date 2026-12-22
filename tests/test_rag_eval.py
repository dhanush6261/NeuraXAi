"""Stage 9 Task 40 retrieval evaluation tests using eval/prompts_rag.jsonl."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from core import config, memory, rag
from engines.base import EngineError


class RagEvalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        data_dir = Path(self.temp.name) / "data"
        patcher = mock.patch.object(config, "DATA_DIR", str(data_dir))
        patcher.start()
        self.addCleanup(patcher.stop)
        mem_patcher = mock.patch.object(memory, "MEMORY_FILE", str(data_dir / "memory.json"))
        mem_patcher.start()
        self.addCleanup(mem_patcher.stop)

    def test_rag_eval_prompt_set_retrieves_expected_sources(self):
        eval_path = Path(__file__).resolve().parents[1] / "eval" / "prompts_rag.jsonl"
        cases = [json.loads(line) for line in eval_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertGreaterEqual(len(cases), 5)

        def offline_embedder(_texts):
            raise EngineError("offline")

        for case in cases:
            rag.index_document(case["doc"], case["text"], embedder=offline_embedder)

        for case in cases:
            with self.subTest(case=case["id"]):
                hits = rag.search_kb(case["query"], limit=2, embedder=offline_embedder)
                self.assertGreaterEqual(len(hits), 1)
                self.assertEqual(hits[0]["filename"], case["doc"])
                self.assertIn(case["expected_substring"], hits[0]["content"])


if __name__ == "__main__":
    unittest.main()
