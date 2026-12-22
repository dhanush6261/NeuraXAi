"""Local voice assistant helpers: audio validation, language mapping, and STT/TTS adapters."""

import os
import pathlib

from core import config

ALLOWED_AUDIO_EXTENSIONS = frozenset({".wav", ".webm", ".ogg", ".mp3", ".m4a"})
SUPPORTED_VOICE_LANGUAGES = ("en-US", "te-IN")


class VoiceUnavailableError(RuntimeError):
    """Raised when an offline server-side STT or TTS backend is not configured."""


def map_voice_language(language: str | None) -> str:
    """Map NeuraXAi language tags or BCP-47 codes to a supported voice locale."""
    if not isinstance(language, str) or not language.strip():
        return "en-US"
    norm = language.strip().lower()
    if norm in ("telugu", "te", "te-in"):
        return "te-IN"
    return "en-US"


def validate_audio_upload(filename: str, payload: bytes) -> tuple[str, bytes]:
    """Validate audio filename extension and bounded byte payload."""
    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("audio filename is required")
    safe_name = os.path.basename(filename.strip())
    ext = pathlib.Path(safe_name).suffix.lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise ValueError("unsupported audio format")
    if not isinstance(payload, (bytes, bytearray)) or len(payload) == 0:
        raise ValueError("audio file is empty")
    if len(payload) > config.MAX_VOICE_BYTES:
        raise ValueError("audio file exceeds size limit")
    return safe_name, bytes(payload)


def voice_status() -> dict:
    """Return current voice assistant capabilities and configuration."""
    return {
        "enabled": config.VOICE_ENABLED,
        "push_to_talk": True,
        "supported_languages": list(SUPPORTED_VOICE_LANGUAGES),
        "max_audio_bytes": config.MAX_VOICE_BYTES,
        "server_stt": False,
        "server_tts": False,
    }


def transcribe_audio(filename: str, payload: bytes, *, language: str | None = None) -> dict:
    """Validate audio and delegate to a server-side STT backend if configured."""
    if not config.VOICE_ENABLED:
        raise PermissionError("voice assistant is disabled (set NEURAXAI_VOICE_ENABLED=true)")
    safe_name, _ = validate_audio_upload(filename, payload)
    locale = map_voice_language(language)
    raise VoiceUnavailableError(
        f"Server-side offline STT is not configured for {safe_name} ({locale}); "
        "use browser push-to-talk."
    )


def synthesize_speech(text: str, *, language: str | None = None) -> bytes:
    """Validate TTS text and delegate to a server-side TTS backend if configured."""
    if not config.VOICE_ENABLED:
        raise PermissionError("voice assistant is disabled (set NEURAXAI_VOICE_ENABLED=true)")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("text is required")
    if len(text) > config.MAX_MESSAGE_CHARS:
        raise ValueError("text is too long")
    locale = map_voice_language(language)
    raise VoiceUnavailableError(
        f"Server-side offline TTS is not configured ({locale}); "
        "use browser speech synthesis."
    )
