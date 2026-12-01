"""Choose an evidence-configured model and handle first-token fallback."""

from collections.abc import Callable, Iterator
import re

from engines.base import EngineError


# This intentionally favours precision over recall: a false positive sends a
# normal question to a specialised model, while a missed coding request still
# receives the configured general model.
_CODE_REQUEST = re.compile(
    r"\b(code|coding|program|function|script|debug|bug|error|traceback|"
    r"python|javascript|typescript|java|sql|html|css|api|regex)\b",
    re.IGNORECASE,
)


def choose_model(message: str, language: str, candidates: dict[str, str], installed: set[str]) -> str | None:
    """Return the first eligible rule target, or ``None`` to use app default.

    ``candidates`` is config-owned so benchmark-backed model choices can be
    changed without touching request-handling code.  A missing model never
    breaks chat: its rule is skipped and the caller retains the normal default.
    """
    if _CODE_REQUEST.search(message):
        preferred = candidates["code"]
    elif language == "telugu":
        preferred = candidates["telugu"]
    else:
        preferred = candidates["default"]
    return preferred if preferred in installed else None


def first_token_with_fallback(
    primary_stream: Iterator[str],
    fallback_stream: Callable[[], Iterator[str]] | None,
    fallback_model: str,
) -> tuple[str, Iterator[str], str | None]:
    """Return the first token and stream, retrying exactly once before output.

    Once the primary yields one token it is returned untouched; later failures
    must not switch models because that would mix answers in one response.
    """
    primary = iter(primary_stream)
    try:
        # A stream that ends without any text is an empty reply, not a failure.
        return next(primary, ""), primary, None
    except EngineError:
        if fallback_stream is None:
            raise

    fallback = iter(fallback_stream())
    return next(fallback, ""), fallback, fallback_model
