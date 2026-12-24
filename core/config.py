"""Environment settings loaded once at import."""

import logging
import math
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit


_LOGGER = logging.getLogger(__name__)
_PROJECT_ROOT = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parents[1]
)


def _read(name, default, parse):
    value = os.environ.get(name)
    if value is None:
        return default
    try:
        return parse(value.strip())
    except (ValueError, OSError, OverflowError):
        _LOGGER.warning("Invalid value for %s; using the default", name)
        return default


def _model(value):
    if not value or any(char.isspace() for char in value):
        raise ValueError
    return value


def _base_url(value):
    url = urlsplit(value)
    if (
        url.scheme not in {"http", "https"}
        or not url.hostname
        or url.username is not None
        or "?" in value
        or "#" in value
        or any(char.isspace() for char in value)
        or url.port == 0
    ):
        raise ValueError
    return value.rstrip("/")


def _positive(number):
    if number <= 0:
        raise ValueError
    return number


def _port(value):
    number = int(value)
    if not 1 <= number <= 65535:
        raise ValueError
    return number


def _timeout(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError
    return _positive(number)


def _temperature(value):
    number = float(value)
    if not 0 <= number <= 2:
        raise ValueError
    return number


def _boolean(value):
    value = value.lower()
    if value in {"1", "true", "yes"}:
        return True
    if value in {"0", "false", "no"}:
        return False
    raise ValueError


def _data_dir(value):
    if not value:
        raise ValueError
    path = _PROJECT_ROOT / value
    if not path.is_absolute():
        raise ValueError
    return os.path.normpath(path)


MODEL = _read("NEURAXAI_MODEL", "phi3:mini", _model)
EMBED_MODEL = _read("NEURAXAI_EMBED_MODEL", "nomic-embed-text", _model)
# Use this installed model once when the primary fails before its first token.
FALLBACK_MODEL = _read("NEURAXAI_FALLBACK_MODEL", "phi3:mini", _model)
OLLAMA_URL = _read("NEURAXAI_OLLAMA_URL", "http://localhost:11434", _base_url)
CONNECT_TIMEOUT = _read("NEURAXAI_CONNECT_TIMEOUT", 3.0, _timeout)
READ_TIMEOUT = _read("NEURAXAI_READ_TIMEOUT", 120.0, _timeout)
TEMPERATURE = _read("NEURAXAI_TEMPERATURE", 0.7, _temperature)
# Task 21's qwen3.5:4b baseline recorded 90% overall, 100% code and 75%
# Telugu pass rates with no errors (vs phi3:mini's 43.3% overall and 17 errors).
# Task 27's 2026-12-04 live comparison recorded 90% quality with and without
# routing, but routing was slower (11.429s versus 7.516s median). Keep it
# opt-in until a specialised route improves quality or latency. Missing models
# still fall back to MODEL.
ROUTING_ENABLED = _read("NEURAXAI_ROUTING_ENABLED", False, _boolean)
ROUTING_CODE_MODEL = _read("NEURAXAI_ROUTING_CODE_MODEL", "qwen3.5:4b", _model)
ROUTING_TELUGU_MODEL = _read("NEURAXAI_ROUTING_TELUGU_MODEL", "qwen3.5:4b", _model)
ROUTING_DEFAULT_MODEL = _read("NEURAXAI_ROUTING_DEFAULT_MODEL", "qwen3.5:4b", _model)
MODEL_TOOL_CALLS_ENABLED = _read("NEURAXAI_MODEL_TOOL_CALLS_ENABLED", False, _boolean)
MAX_MESSAGE_CHARS = _read("NEURAXAI_MAX_MESSAGE_CHARS", 4000, lambda value: _positive(int(value)))
# Ollama's context window in tokens, sent as num_ctx. phi3:mini is a 4k-context
# model; raise this for models (and RAM) that allow a larger window.
NUM_CTX = _read("NEURAXAI_NUM_CTX", 4096, lambda value: _positive(int(value)))
# Tokens of the window kept free for the model's reply.
REPLY_TOKENS = _read("NEURAXAI_REPLY_TOKENS", 1024, lambda value: _positive(int(value)))
# Estimated-token budget for the system message, history and latest message.
def context_budget(num_ctx):
    """Estimated-token budget for a context window, keeping REPLY_TOKENS free."""
    return num_ctx - REPLY_TOKENS if num_ctx > REPLY_TOKENS else num_ctx // 2


CONTEXT_TOKENS = context_budget(NUM_CTX)
# Old name, kept so existing callers keep working: the budget is now in
# estimated tokens (see core/tokens.py), not characters.
CONTEXT_CHARS = CONTEXT_TOKENS
# A memory backup holds all chat history, so it gets a far larger cap than a chat message.
MAX_IMPORT_BYTES = _read(
    "NEURAXAI_MAX_IMPORT_BYTES", 50 * 1024 * 1024, lambda value: _positive(int(value))
)
MAX_UPLOAD_BYTES = _read(
    "NEURAXAI_MAX_UPLOAD_BYTES", 30 * 1024 * 1024, lambda value: _positive(int(value))
)
# Bound uncompressed .xlsx/.docx zip expansion before openpyxl/python-docx loads it.
MAX_ARCHIVE_UNCOMPRESSED_BYTES = _read(
    "NEURAXAI_MAX_ARCHIVE_UNCOMPRESSED_BYTES", 100 * 1024 * 1024, lambda value: _positive(int(value))
)
MAX_ARCHIVE_ENTRIES = _read(
    "NEURAXAI_MAX_ARCHIVE_ENTRIES", 10000, lambda value: _positive(int(value))
)
# Uploaded documents consume only part of the model context so the system
# rules, the user's request, and a useful reply always remain available.
MAX_UPLOAD_TEXT_TOKENS = _read(
    "NEURAXAI_MAX_UPLOAD_TEXT_TOKENS", 1024, lambda value: _positive(int(value))
)
DEBUG = _read("NEURAXAI_DEBUG", False, _boolean)
PORT = _read("NEURAXAI_PORT", 5000, _port)
WEB_ENABLED = _read("NEURAXAI_WEB_ENABLED", False, _boolean)
WEB_FETCH_TIMEOUT = _read("NEURAXAI_WEB_FETCH_TIMEOUT", 10.0, _timeout)
WEB_MAX_BYTES = _read(
    "NEURAXAI_WEB_MAX_BYTES", 1024 * 1024, lambda value: _positive(int(value))
)
WEB_MAX_CHARS = _read(
    "NEURAXAI_WEB_MAX_CHARS", 6000, lambda value: _positive(int(value))
)
VOICE_ENABLED = _read("NEURAXAI_VOICE_ENABLED", True, _boolean)
MAX_VOICE_BYTES = _read(
    "NEURAXAI_MAX_VOICE_BYTES", 10 * 1024 * 1024, lambda value: _positive(int(value))
)
AUTOMATION_ENABLED = _read("NEURAXAI_AUTOMATION_ENABLED", False, _boolean)
MCP_ENABLED = _read("NEURAXAI_MCP_ENABLED", False, _boolean)
MCP_TIMEOUT = _read("NEURAXAI_MCP_TIMEOUT", 10.0, _timeout)
CLOUD_ENABLED = _read("NEURAXAI_CLOUD_ENABLED", False, _boolean)
CLOUD_BASE_URL = _read("NEURAXAI_CLOUD_BASE_URL", "https://api.openai.com/v1", _base_url)
CLOUD_MODEL = _read("NEURAXAI_CLOUD_MODEL", "gpt-4o-mini", _model)
LAN_MODE = _read("NEURAXAI_LAN_MODE", False, _boolean)
LLM_MAX_CONCURRENT = _read("NEURAXAI_LLM_MAX_CONCURRENT", 2, lambda value: _positive(int(value)))
LLM_MAX_QUEUE = _read("NEURAXAI_LLM_MAX_QUEUE", 12, lambda value: max(0, int(value)))
LLM_QUEUE_TIMEOUT_S = _read("NEURAXAI_LLM_QUEUE_TIMEOUT_S", 30.0, _timeout)
WAITRESS_THREADS = _read("NEURAXAI_WAITRESS_THREADS", 16, lambda value: max(4, int(value)))
LAN_REQUIRE_HOST_APPROVAL = _read("NEURAXAI_LAN_REQUIRE_HOST_APPROVAL", True, _boolean)
DATA_DIR = _read("NEURAXAI_DATA_DIR", str(_PROJECT_ROOT / "data"), _data_dir)
