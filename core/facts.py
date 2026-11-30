"""Deterministic commands for structured local facts."""

import re

_CATEGORIES = "preferences|skills|hobbies|goals|projects"


def _values(raw: str) -> list[str]:
    """Split the documented multi-value syntax without guessing natural language."""
    return [value.strip() for value in re.split(r"\\s+(?:and)\\s+|\\s*,\\s*", raw) if value.strip()]


def parse(text: str):
    text = text.strip()
    match = re.fullmatch(r"Remember that I know (.+)", text, re.IGNORECASE)
    if match:
        return ("add", "skills", _values(match.group(1)))

    match = re.fullmatch(r"My goal is (.+)", text, re.IGNORECASE)
    if match:
        return ("add", "goals", _values(match.group(1)))

    match = re.fullmatch(r"What (preferences|skills|hobbies|goals|projects) do I have\\?", text, re.IGNORECASE)
    if match:
        return ("list", match.group(1).casefold(), None)

    match = re.fullmatch(r"Remove (.+) from my (preferences|skills|hobbies|goals|projects)", text, re.IGNORECASE)
    if match:
        return ("remove", match.group(2).casefold(), match.group(1).strip())

    if text.casefold() == "show all my saved memories":
        return ("all", None, None)
    return None


def reply(command, memory) -> str:
    action, category, value = command
    if action == "add":
        added = [item for item in value if memory.add_fact(category, item)]
        duplicates = [item for item in value if item not in added]
        messages = []
        if added:
            messages.append(f"Saved {', '.join(added)} under {category}.")
        if duplicates:
            messages.append(f"{', '.join(duplicates)} is already saved under {category}.")
        return " ".join(messages)

    if action == "remove":
        if memory.remove_fact(category, value):
            return f"Removed {value} from {category}."
        return f"{value} is not saved under {category}."

    facts = memory.get_facts()
    if action == "list":
        return ", ".join(facts.get(category, [])) or f"No {category} saved."
    return "\n".join(
        f"{key}: {', '.join(values)}" for key, values in facts.items() if values
    ) or "No saved memories."
