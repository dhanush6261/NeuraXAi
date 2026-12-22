"""Bounded multi-step agent workflow state machine backed by SQLite."""

from contextlib import closing
import json
import time
import uuid

from core import db, memory
from safety import kill_switch

MAX_WORKFLOW_STEPS = 10


_WORKFLOW_COLS = "id, goal, status, steps_json, max_steps, current_step, created_at, updated_at"


def _row_to_workflow(row) -> dict:
    wf_id, goal, status, steps_json, max_steps, current_step, created_at, updated_at = row
    return {
        "id": wf_id,
        "goal": goal,
        "status": status,
        "steps": json.loads(steps_json),
        "max_steps": max_steps,
        "current_step": current_step,
        "created_at": created_at,
        "updated_at": updated_at,
    }


def create_workflow(goal: str, steps: list[dict], *, max_steps: int = 5) -> dict:
    """Validate and persist a bounded multi-step workflow."""
    if not isinstance(goal, str) or not goal.strip():
        raise ValueError("goal must be a non-empty string")
    if isinstance(max_steps, bool) or not isinstance(max_steps, int) or not 1 <= max_steps <= MAX_WORKFLOW_STEPS:
        raise ValueError(f"max_steps must be an integer between 1 and {MAX_WORKFLOW_STEPS}")
    if not isinstance(steps, list) or not steps:
        raise ValueError("steps must be a non-empty list")
    if len(steps) > max_steps:
        raise ValueError(f"workflow exceeds max_steps ({max_steps})")

    normalized_steps = []
    for idx, step in enumerate(steps):
        if not isinstance(step, dict):
            raise ValueError(f"step {idx} must be an object")
        tool = step.get("tool")
        args = step.get("arguments", {})
        if not isinstance(tool, str) or not tool.strip():
            raise ValueError(f"step {idx} missing tool name")
        if not isinstance(args, dict):
            raise ValueError(f"step {idx} arguments must be an object")
        normalized_steps.append(
            {
                "index": idx,
                "tool": tool.strip(),
                "arguments": args,
                "description": str(step.get("description") or tool.strip()),
                "status": "pending",
                "output": None,
                "error": None,
            }
        )

    wf_id = uuid.uuid4().hex[:12]
    now = time.time()
    with memory._WRITE_LOCK, closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        conn.execute(
            """
            INSERT INTO workflows (id, goal, status, steps_json, max_steps, current_step, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (wf_id, goal.strip(), "pending", json.dumps(normalized_steps), max_steps, 0, now, now),
        )
        conn.commit()
    return get_workflow(wf_id)


def get_workflow(workflow_id: str) -> dict | None:
    with closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        row = conn.execute(
            f"SELECT {_WORKFLOW_COLS} FROM workflows WHERE id = ?",  # nosec B608
            (workflow_id,),
        ).fetchone()
        return _row_to_workflow(row) if row is not None else None


def list_workflows(*, limit: int = 20) -> list[dict]:
    with closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        rows = conn.execute(
            f"SELECT {_WORKFLOW_COLS} FROM workflows ORDER BY updated_at DESC LIMIT ?",  # nosec B608
            (max(1, min(int(limit), 100)),),
        ).fetchall()
        return [_row_to_workflow(r) for r in rows]


def _save_workflow(wf: dict) -> dict:
    wf["updated_at"] = time.time()
    with memory._WRITE_LOCK, closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        conn.execute(
            """
            UPDATE workflows
            SET status = ?, steps_json = ?, current_step = ?, updated_at = ?
            WHERE id = ?
            """,
            (wf["status"], json.dumps(wf["steps"]), wf["current_step"], wf["updated_at"], wf["id"]),
        )
        conn.commit()
    return wf


def abort_workflow(workflow_id: str) -> dict | None:
    wf = get_workflow(workflow_id)
    if wf is None:
        return None
    if wf["status"] not in ("completed", "failed"):
        wf["status"] = "aborted"
        _save_workflow(wf)
    return wf


def run_workflow(
    workflow_id: str,
    *,
    executor,
    approval_tokens: dict | None = None,
    approval_gate=None,
) -> dict | None:
    """Execute workflow steps sequentially with kill-switch, step cap, and T2 pause/resume."""
    wf = get_workflow(workflow_id)
    if wf is None:
        return None
    if wf["status"] in ("completed", "aborted"):
        return wf

    tokens = approval_tokens if isinstance(approval_tokens, dict) else {}
    wf["status"] = "running"
    steps = wf["steps"]

    while wf["current_step"] < len(steps):
        if kill_switch.is_killed():
            wf["status"] = "aborted"
            return _save_workflow(wf)
        if wf["current_step"] >= wf["max_steps"]:
            wf["status"] = "failed"
            return _save_workflow(wf)

        step = steps[wf["current_step"]]
        token = tokens.get(str(wf["current_step"])) or tokens.get(step["tool"])
        result = executor.execute(
            step["tool"],
            step["arguments"],
            approval_token=token,
            approval_gate=approval_gate,
            calls_this_turn=0,
        )
        if not result.ok:
            err = result.error or "step failed"
            if "emergency stop" in err.lower():
                step["status"] = "aborted"
                step["error"] = err
                wf["status"] = "aborted"
                return _save_workflow(wf)
            if "approval" in err.lower():
                step["status"] = "awaiting_approval"
                step["error"] = err
                wf["status"] = "awaiting_approval"
                return _save_workflow(wf)
            step["status"] = "failed"
            step["error"] = err
            wf["status"] = "failed"
            return _save_workflow(wf)

        step["status"] = "completed"
        step["output"] = result.output
        step["error"] = None
        wf["current_step"] += 1

    wf["status"] = "completed"
    return _save_workflow(wf)
