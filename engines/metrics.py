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


def detailed_model_stats():
    """Return per-model medians plus p95 latency and success_rate."""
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

    def p95_or_none(values):
        if not values:
            return None
        ordered = sorted(values)
        idx = min(len(ordered) - 1, int(0.95 * (len(ordered) - 1) + 0.9999))
        return ordered[idx]

    result = []
    for model in sorted(grouped):
        samples = grouped[model]
        successful = [sample for sample in samples if sample[3]]
        total_times = [sample[1] for sample in successful]
        result.append({
            "model": model,
            "requests": len(samples),
            "successes": len(successful),
            "failures": len(samples) - len(successful),
            "success_rate": round(len(successful) / len(samples), 4) if samples else 0.0,
            "median_first_token_ms": median_or_none([sample[0] for sample in successful if sample[0] is not None]),
            "median_total_ms": median_or_none(total_times),
            "p95_total_ms": p95_or_none(total_times),
            "median_tokens_per_second": median_or_none([sample[2] for sample in successful if sample[2] is not None]),
        })
    return result


def recommend_fastest_model(stats=None, *, min_success_rate: float = 0.8):
    """Return the model with the lowest median_total_ms among reliable models."""
    rows = detailed_model_stats() if stats is None else stats
    candidates = [
        row for row in rows
        if row.get("successes", 0) > 0
        and row.get("success_rate", 0.0) >= min_success_rate
        and row.get("median_total_ms") is not None
    ]
    if not candidates:
        return None
    best = min(candidates, key=lambda row: row["median_total_ms"])
    return best["model"]
