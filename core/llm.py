"""Backward-compatible AI helpers backed by the configured model engine.

All provider HTTP logic lives in engines/. Existing routes and internal helpers
continue to import these small functions while Task 22 transitions callers.
"""

from engines import ollama_engine
from engines.base import EngineError
from engines.ollama_engine import OllamaEngine

# Keep the existing public error name and test seam stable during the migration.
OllamaError = EngineError
requests = ollama_engine.requests
_ENGINE = OllamaEngine()


def ask_llm_stream(messages):
    """Yield a streamed reply from the configured engine."""
    yield from _ENGINE.chat_stream(messages)


def ask_llm(messages, response_format=None):
    """Return one complete reply for summaries and structured internal work."""
    return _ENGINE.chat(messages, response_format=response_format)
