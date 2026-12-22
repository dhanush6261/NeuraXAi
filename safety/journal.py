"""Append-only undo/rollback journal for reversible Stage 12/13 tool actions."""

import json
from pathlib import Path
import time
import uuid

from core import config


class UndoJournal:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else Path(config.DATA_DIR) / "undo_journal.jsonl"

    def record(self, *, tool: str, description: str, undo_action: str, payload: dict | None = None) -> dict:
        entry = {
            "id": uuid.uuid4().hex[:12],
            "time": time.time(),
            "tool": str(tool),
            "description": str(description),
            "undo_action": str(undo_action),
            "payload": payload if isinstance(payload, dict) else {},
            "undone": False,
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
        return entry

    def read(self, *, limit: int = 50) -> list[dict]:
        if not self.path.exists():
            return []
        entries = []
        with self.path.open(encoding="utf-8") as file:
            for line in file:
                try:
                    item = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(item, dict):
                    entries.append(item)
        return entries[-max(1, limit):]

    def undo_last(self, handlers: dict) -> dict | None:
        entries = self.read(limit=500)
        target = next((item for item in reversed(entries) if not item.get("undone")), None)
        if target is None:
            return None
        action = target.get("undo_action")
        handler = handlers.get(action)
        if handler is None:
            raise ValueError(f"no rollback handler registered for {action}")
        handler(target.get("payload") or {})
        target["undone"] = True
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("w", encoding="utf-8") as file:
            for item in entries:
                file.write(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n")
        return target
