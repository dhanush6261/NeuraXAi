"""Route a first-token failure to one configured fallback model."""

from collections.abc import Callable, Iterator

from engines.base import EngineError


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
