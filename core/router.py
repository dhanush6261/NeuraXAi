"""Conservative deterministic routing for read-only local tools."""
import re
import json

TOOL_CALL_FORMAT = {"type":"object","properties":{"tool":{"type":"string"},"arguments":{"type":"object"}},"required":["tool","arguments"],"additionalProperties":False}

def proposed_tool_call(raw, registry):
    """Return one safe proposal or None; malformed model text never executes."""
    try: proposal=json.loads(raw)
    except (TypeError, json.JSONDecodeError): return None
    if not isinstance(proposal,dict) or not isinstance(proposal.get("tool"),str) or not isinstance(proposal.get("arguments"),dict): return None
    if registry.get(proposal["tool"]) is None: return None
    return proposal["tool"], proposal["arguments"]
def route(message):
    text = message.strip().lower().rstrip("?!.")
    if text in {"what is the date", "what is today's date", "today's date", "ఈరోజు తేదీ ఏమిటి"}: return ("date", {})
    city = re.fullmatch(r"what time is it in ([a-z ]+)", text)
    if city: return ("time", {"city": city.group(1).strip()})
    if text in {"what time is it", "time now", "ఇప్పుడు సమయం ఎంత"}: return ("time", {})
    if text in {"show my laptop ram", "show system info", "నా ల్యాప్‌టాప్ ర్యామ్ చూపించు"}: return ("system_info", {})
    if text in {"show files in approved folder", "list approved files"}: return ("list_files", {})
    words = re.fullmatch(r"count (?:the )?words? in (.+)", text, re.DOTALL)
    if words: return ("count_text", {"text": words.group(1)})
    match = re.fullmatch(r"convert\s+(-?\d+(?:\.\d+)?)\s+([a-z]+)\s+to\s+([a-z]+)", text)
    if not match: match = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s+([a-z]+)\s+ని\s+([a-z]+)\s+కి\s+మార్చు", text)
    if match: return ("convert", {"value": float(match.group(1)), "source": match.group(2), "target": match.group(3)})
    return None
