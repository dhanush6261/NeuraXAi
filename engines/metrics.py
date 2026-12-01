"""Persist privacy-safe request performance measurements."""

from collections import defaultdict
from contextlib import closing
import os
from statistics import median

from core import db, memory


def stats_db_path():
    """Keep anonymous performance data separate from the optional chat memory.

    The file sits next to the memory database, so anything that redirects
    memory storage (tests, eval runs) keeps its stats out of the real data
    folder too.
    """
    return os.path.join(os.path.dirname(memory.db_path()), "neuraxai-stats.db")


def record_request(model, first_token_ms, total_ms, tokens_per_second, success):
    """Record timings only; deliberately never accept message or reply text."""
    with closing(db.connect(stats_db_path())) as conn:
        conn.execute(
            """
            INSERT INTO request_stats
                (model, first_token_ms, total_ms, tokens_per_second, success)
            VALUES (?, ?, ?, ?, ?)
            """,
            (model, first_token_ms, total_ms, tokens_per_second, int(success)),
        )


def model_stats():
    """Return per-model medians suitable for the local ``/stats`` endpoint."""
    with closing(db.connect(stats_db_path())) as conn:
        rows = conn.execute(
            """
            SELECT model, first_token_ms, total_ms, tokens_per_second, success
            FROM request_stats ORDER BY id
            """
        ).fetchall()

    grouped = defaultdict(list)
    for row in rows:
        grouped[row[0]].append(row[1:])

    def median_or_none(values):
        return median(values) if values else None

    result = []
    for model in sorted(grouped):
        samples = grouped[model]
        successful = [sample for sample in samples if sample[3]]
        result.append({
            "model": model,
            "requests": len(samples),
            "successes": len(successful),
            "failures": len(samples) - len(successful),
            "median_first_token_ms": median_or_none([sample[0] for sample in successful if sample[0] is not None]),
            "median_total_ms": median_or_none([sample[1] for sample in successful]),
            "median_tokens_per_second": median_or_none([sample[2] for sample in successful if sample[2] is not None]),
        })
    return result
