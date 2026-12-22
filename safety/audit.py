"""Append-only local audit records for tool policy decisions."""

import json
import time
from pathlib import Path

from core import config


_SENSITIVE_KEYS = frozenset(
    {"api_key", "apikey", "token", "secret", "password", "authorization", "bearer", "credential"}
)


def _redact(value):
    if isinstance(value, dict):
        return {
            k: ("[REDACTED]" if str(k).lower() in _SENSITIVE_KEYS else _redact(v))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


class AuditLog:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else Path(config.DATA_DIR) / "audit.jsonl"

    def write(self, *, tool, arguments, outcome):
        raw_args = arguments if isinstance(arguments, dict) else {"value": arguments}
        record = {
            "time": time.time(),
            "tool": str(tool),
            "arguments": _redact(raw_args),
            "outcome": str(outcome),
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record, ensure_ascii=False, sort_keys=True, default=str) + "\n")
        return record

    def read(self):
        if not self.path.exists():
            return []
        records = []
        with self.path.open(encoding="utf-8") as file:
            for line in file:
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(record, dict):
                    records.append(record)
        return records
