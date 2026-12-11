"""Read-only text counters."""
import re
def count_text(text):
    if not isinstance(text,str): raise ValueError("text must be a string")
    return {"words":len(re.findall(r"\S+",text)),"lines":0 if not text else len(text.splitlines())}
