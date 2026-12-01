"""Deterministic checks used by the local evaluation runner."""
import re


def evaluate(response, checks):
    lines=[line for line in response.splitlines() if line.strip()]
    bullets=sum(bool(re.match(r"^\\s*[-*]\\s+", line)) for line in lines)
    results=[]
    for check in checks:
        kind,value=check["kind"],check["value"]
        folded=response.casefold()
        if kind=="contains": ok=str(value).casefold() in folded
        elif kind=="not_contains": ok=str(value).casefold() not in folded
        elif kind=="max_lines": ok=len(lines)<=value
        elif kind=="min_lines": ok=len(lines)>=value
        elif kind=="min_bullets": ok=bullets>=value
        elif kind=="max_bullets": ok=bullets<=value
        elif kind=="telugu": ok=bool(re.search(r"[\\u0C00-\\u0C7F]", response))
        else: raise ValueError(f"Unknown check kind: {kind}")
        results.append({"kind":kind,"value":value,"passed":ok})
    return results
