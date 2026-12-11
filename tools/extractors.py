"""Safe, bounded extraction for Task 33 text uploads."""

from core.tokens import estimate_tokens


def cap_text(text, max_tokens):
    """Return UTF-8 text clipped to an estimated-token budget."""
    if estimate_tokens(text) <= max_tokens:
        return text
    low, high = 0, len(text)
    while low < high:
        middle = (low + high + 1) // 2
        if estimate_tokens(text[:middle]) <= max_tokens:
            low = middle
        else:
            high = middle - 1
    return text[:low]
