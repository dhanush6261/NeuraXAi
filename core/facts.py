"""Deterministic structured-memory commands."""
import re
def parse(text):
 m=re.fullmatch(r"Remember that I know (.+)",text.strip(),re.I)
 if m:return ("add","skills",m.group(1))
 m=re.fullmatch(r"My goal is (.+)",text.strip(),re.I)
 if m:return ("add","goals",m.group(1))
 m=re.fullmatch(r"What (skills|hobbies|goals|projects|preferences) do I have\?",text.strip(),re.I)
 if m:return ("list",m.group(1),None)
 m=re.fullmatch(r"Remove (.+) from my (hobbies|skills|goals|projects|preferences)",text.strip(),re.I)
 if m:return ("remove",m.group(2),m.group(1))
 if text.strip().casefold()=="show all my saved memories":return ("all",None,None)
 return None
def reply(command,memory):
 action,category,value=command
 if action=="add": return f"Saved {value} under {category}." if memory.add_fact(category,value) else f"{value} is already saved under {category}."
 if action=="remove": return f"Removed {value} from {category}." if memory.remove_fact(category,value) else f"{value} is not saved under {category}."
 facts=memory.get_facts()
 if action=="list":return ", ".join(facts.get(category,[])) or f"No {category} saved."
 return "\n".join(f"{k}: {', '.join(v)}" for k,v in facts.items() if v) or "No saved memories."
