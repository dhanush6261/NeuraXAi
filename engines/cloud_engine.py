"""Opt-in cloud model engine adapter with explicit privacy consent and secret lookup."""

from collections.abc import Iterator, Sequence
import json
from typing import Any

import requests

from core import config
from engines.base import Engine, EngineError, Message
from safety.audit import AuditLog
from safety.net import validate_public_url
from safety.secrets import get_secret


class CloudPrivacyError(EngineError):
    """Raised when cloud inference is requested without opt-in config, consent, or credentials."""


class CloudEngine(Engine):
    """OpenAI-compatible HTTPS cloud adapter gated by CLOUD_ENABLED and explicit consent."""

    def __init__(self, model: str | None = None, *, consent: bool = False):
        self.model = model or config.CLOUD_MODEL
        self.consent = bool(consent)

    def for_model(self, model: str) -> "CloudEngine":
        return CloudEngine(model, consent=self.consent)

    def _require_ready(self) -> tuple[str, str]:
        if not config.CLOUD_ENABLED:
            raise CloudPrivacyError("Cloud AI is disabled (set NEURAXAI_CLOUD_ENABLED=true)")
        if not self.consent:
            raise CloudPrivacyError("Explicit user consent is required before sending data to cloud AI")
        api_key = get_secret("CLOUD_API_KEY")
        if not api_key:
            raise CloudPrivacyError("Cloud API key missing (set NEURAXAI_SECRET_CLOUD_API_KEY)")
        base_url = validate_public_url(config.CLOUD_BASE_URL)
        return base_url.rstrip("/"), api_key

    def health(self) -> None:
        self._require_ready()

    def list_models(self) -> list[str]:
        return [self.model] if config.CLOUD_ENABLED else []

    def chat(
        self,
        messages: Sequence[Message],
        *,
        response_format: dict[str, Any] | None = None,
        options: dict[str, Any] | None = None,
    ) -> str:
        base_url, api_key = self._require_ready()
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": list(messages),
            "stream": False,
        }
        if options and "temperature" in options:
            payload["temperature"] = options["temperature"]
        if response_format is not None:
            payload["response_format"] = response_format

        AuditLog().write(tool="cloud_chat", arguments={"model": self.model, "consent": True}, outcome="allowed")
        try:
            resp = requests.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json=payload,
                timeout=config.READ_TIMEOUT,
            )
            resp.raise_for_status()
            data = resp.json()
        except (requests.RequestException, ValueError) as exc:
            raise EngineError("Cloud inference request failed") from exc

        choices = data.get("choices") or []
        if not choices:
            raise EngineError("Cloud provider returned no choices")
        content = (choices[0].get("message") or {}).get("content")
        if not isinstance(content, str):
            raise EngineError("Cloud provider returned invalid response content")
        return content

    def chat_stream(
        self,
        messages: Sequence[Message],
        *,
        options: dict[str, Any] | None = None,
        metrics: dict[str, Any] | None = None,
    ) -> Iterator[str]:
        base_url, api_key = self._require_ready()
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": list(messages),
            "stream": True,
        }
        if options and "temperature" in options:
            payload["temperature"] = options["temperature"]

        AuditLog().write(tool="cloud_chat", arguments={"model": self.model, "consent": True}, outcome="allowed")
        try:
            resp = requests.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json=payload,
                stream=True,
                timeout=config.READ_TIMEOUT,
            )
            resp.raise_for_status()
        except requests.RequestException as exc:
            raise EngineError("Cloud streaming request failed") from exc

        try:
            for raw_line in resp.iter_lines(decode_unicode=True):
                if not raw_line or not raw_line.startswith("data:"):
                    continue
                body = raw_line[5:].strip()
                if body == "[DONE]":
                    break
                try:
                    chunk = json.loads(body)
                except json.JSONDecodeError:
                    continue
                delta = ((chunk.get("choices") or [{}])[0].get("delta") or {}).get("content")
                if isinstance(delta, str) and delta:
                    yield delta
        finally:
            resp.close()
