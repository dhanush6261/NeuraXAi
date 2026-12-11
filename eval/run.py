"""Run the fixed prompt set through NeuraXAi's own chat pipeline.

Each prompt goes through the app's /chat route in-process (shortcuts, name
capture, language detection, system prompt and context settings), not
straight to Ollama, so results describe what users actually get. Memory is
off and memory storage points at a temporary folder, so a run never reads or
writes your saved memory. Temperature is 0 so repeated runs are comparable.

    python -m eval.run --model phi3:mini
    python -m eval.run --model qwen3.5:4b --baseline
    python -m eval.run --model qwen3.5:4b --routing --baseline
    python -m eval.run --model qwen3.5:4b --tools
"""
import argparse
import json
import re
import statistics
import tempfile
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from unittest import mock

from eval.checks import evaluate

ROOT = Path(__file__).resolve().parent
PROMPTS = ROOT / "prompts.jsonl"
TOOL_PROMPTS = ROOT / "prompts_tools.jsonl"


def load_prompts(path=PROMPTS):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def tool_selection_messages(prompt, definitions):
    """Create the small, constrained prompt used to score tool selection."""
    return [
        {
            "role": "system",
            "content": (
                "Choose the one local tool that best answers the user. Return only "
                "a JSON object with tool and arguments. Available tools: "
                + json.dumps(definitions, ensure_ascii=False)
            ),
        },
        {"role": "user", "content": prompt},
    ]


def run_tool_selection(model, url=None, prompts=None):
    """Record whether a model selects the expected registered local tool."""
    import app as app_module
    from core import config
    from core.llm import ask_llm
    from core.router import TOOL_CALL_FORMAT, proposed_tool_call

    records = []
    with mock.patch.multiple(
        config, MODEL=model, FALLBACK_MODEL=model, TEMPERATURE=0.0,
        **({"OLLAMA_URL": url.rstrip("/")} if url else {})
    ):
        for item in prompts or load_prompts(TOOL_PROMPTS):
            started = time.perf_counter()
            try:
                raw = ask_llm(
                    tool_selection_messages(item["prompt"], app_module._TOOLS.definitions()),
                    response_format=TOOL_CALL_FORMAT,
                    model=model,
                )
                proposal = proposed_tool_call(raw, app_module._TOOLS)
                selected, error = (proposal[0] if proposal else None), None
            except Exception as err:
                selected, error = None, str(err)
            records.append({
                **item,
                "category": "tool_selection",
                "selected_tool": selected,
                "error": error,
                "latency_seconds": round(time.perf_counter() - started, 3),
                "passed": error is None and selected == item["tool"],
            })
    return records


def _ask(client, prompt):
    started = time.perf_counter()
    response = client.post("/chat", json={"message": prompt, "memory": False})
    text = response.get_data(as_text=True)
    latency = round(time.perf_counter() - started, 3)
    if response.status_code != 200:
        error = (response.get_json(silent=True) or {}).get("error") or f"HTTP {response.status_code}"
        return None, error, latency
    if "\n\n[Error: " in text:
        return None, text.split("\n\n[Error: ", 1)[1].rstrip("]"), latency
    return text, None, latency


def run(model, url=None, prompts=None, routing=False):
    """Return one record per prompt; a failed prompt is recorded, not fatal."""
    import app as app_module
    from core import config, memory

    records = []
    with tempfile.TemporaryDirectory() as scratch, mock.patch.multiple(
        config, MODEL=model, FALLBACK_MODEL=model, TEMPERATURE=0.0, ROUTING_ENABLED=routing,
        **({"OLLAMA_URL": url.rstrip("/")} if url else {})
    ), mock.patch.object(memory, "MEMORY_FILE", str(Path(scratch) / "memory.json")):
        client = app_module.app.test_client()
        for item in prompts or load_prompts():
            text, error, latency = _ask(client, item["prompt"])
            checks = [] if error else evaluate(text, item["checks"])
            records.append({
                **item,
                "response": text,
                "error": error,
                "latency_seconds": latency,
                "checks": checks,
                "passed": error is None and all(check["passed"] for check in checks),
            })
    return records


def summarize(records):
    by_category = defaultdict(list)
    for record in records:
        by_category[record["category"]].append(record)
    summary = {
        category: {
            "pass_rate": round(sum(r["passed"] for r in values) / len(values), 3),
            "median_latency": statistics.median(r["latency_seconds"] for r in values),
            "errors": sum(r["error"] is not None for r in values),
        }
        for category, values in sorted(by_category.items())
    }
    summary["overall"] = {
        "pass_rate": round(sum(r["passed"] for r in records) / len(records), 3),
        "median_latency": statistics.median(r["latency_seconds"] for r in records),
        "errors": sum(r["error"] is not None for r in records),
    }
    return summary


def save(model, records, out_dir, baseline=False, routing=False, tool_selection=False):
    safe_model = re.sub(r"[^A-Za-z0-9._-]+", "-", model)
    out_dir.mkdir(parents=True, exist_ok=True)
    suffix = "-tools" if tool_selection else ("-routing" if routing else "")
    name = f"baseline-{safe_model}{suffix}.json" if baseline else f"{safe_model}{suffix}-{datetime.now():%Y%m%d-%H%M%S}.json"
    path = out_dir / name
    output = {
        "model": model,
        "routing_enabled": routing,
        "tool_selection": tool_selection,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "summary": summarize(records),
        "records": records,
    }
    path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    return path, output["summary"]


def can_save_baseline(records):
    """Return false when transport failures would make a baseline misleading."""
    return not any(record["error"] is not None for record in records)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--model", required=True, help="Ollama model tag, e.g. phi3:mini")
    parser.add_argument("--url", help="Ollama base URL (default: the app's configured URL)")
    parser.add_argument("--baseline", action="store_true",
                        help="save as eval/results/baseline-<model>.json, which git does not ignore")
    parser.add_argument("--routing", action="store_true",
                        help="enable Task 27 automatic routing for this run")
    parser.add_argument("--tools", action="store_true",
                        help="record model tool-selection accuracy using eval/prompts_tools.jsonl")
    parser.add_argument("--out", type=Path, default=ROOT / "results", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    records = run_tool_selection(args.model, args.url) if args.tools else run(args.model, args.url, routing=args.routing)
    if args.baseline and not can_save_baseline(records):
        parser.error("refusing to save a baseline because one or more prompts had model errors")
    path, summary = save(args.model, records, args.out, args.baseline, args.routing, args.tools)
    width = max(len(name) for name in summary)
    for name, row in summary.items():
        print(f"{name:{width}}  pass {row['pass_rate']:6.1%}  median {row['median_latency']:6.2f}s"
              + (f"  errors {row['errors']}" if row["errors"] else ""))
    print(f"Saved {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
