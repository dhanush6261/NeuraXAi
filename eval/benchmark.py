"""Repeatable synthetic performance benchmark for Stage 19 optimization."""

import json
from pathlib import Path
from statistics import median
import tempfile
import time
from unittest.mock import patch

import app as neurax_app
from core import config, rag
from engines.hardware import system_info


def _summary_ms(samples_ms: list[float]) -> dict:
    ordered = sorted(samples_ms)
    idx = min(len(ordered) - 1, int(0.95 * (len(ordered) - 1) + 0.9999))
    return {
        "samples": len(ordered),
        "p50_ms": round(median(ordered), 3),
        "p95_ms": round(ordered[idx], 3),
        "max_ms": round(ordered[-1], 3),
    }


def run_local_benchmark(*, iterations: int = 10, save_path: Path | None = None) -> dict:
    """Measure local route latency and SQLite/RAG throughput using synthetic data."""
    iters = max(1, min(int(iterations), 100))
    client = neurax_app.app.test_client()

    route_ms = []
    for _ in range(iters):
        t0 = time.perf_counter()
        resp = client.get("/safety/status")
        if resp.status_code != 200:
            raise RuntimeError(f"/safety/status returned {resp.status_code}")
        route_ms.append((time.perf_counter() - t0) * 1000.0)

    rag_ms = []
    with tempfile.TemporaryDirectory() as tmp:
        with (
            patch.object(config, "DATA_DIR", tmp),
            patch("core.memory.db_path", return_value=str(Path(tmp) / "bench.db")),
        ):
            rag.index_document(
                "bench.txt",
                "NeuraXAi local SQLite FTS5 benchmark paragraph.\n" * 20,
                embedder=lambda _texts: [],
            )
            for _ in range(iters):
                t0 = time.perf_counter()
                hits = rag.search_kb("NeuraXAi FTS5 benchmark", limit=4, embedder=lambda _texts: [])
                if not hits:
                    raise RuntimeError("RAG benchmark search returned no hits")
                rag_ms.append((time.perf_counter() - t0) * 1000.0)

    report = {
        "hardware": system_info(),
        "safety_status_route": _summary_ms(route_ms),
        "rag_fts5_search": _summary_ms(rag_ms),
    }
    if save_path is not None:
        out = Path(save_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(run_local_benchmark(), indent=2))
