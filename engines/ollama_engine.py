"""Ollama implementation of the provider-neutral model engine."""

import json
import logging
from collections.abc import Iterator, Sequence
from typing import Any

import requests
from urllib3.exceptions import ReadTimeoutError

from core import config
from engines.base import Engine, EngineError, Message

_LOG = logging.getLogger(__name__)


class OllamaEngine(Engine):
    def __init__(self, *, model: str | None = None, base_url: str | None = None):
        self._model = model
        self._base_url = base_url

    @property
    def model(self):
        return self._model or config.MODEL

    @property
    def base_url(self):
        return (self._base_url or config.OLLAMA_URL).rstrip("/")

    def _unreachable(self):
        return EngineError(f"Ollama is not reachable at {self.base_url}. Start Ollama and try again.")

    def _options(self, options):
        return {"temperature": config.TEMPERATURE, "num_ctx": config.NUM_CTX, **(options or {})}

    def _raise_for_status(self, response):
        if response.status_code == 404:
            raise EngineError(f'Model "{self.model}" is not installed. Run: ollama pull {self.model}')
        if not 200 <= response.status_code < 300:
            try: body = response.json()
            except (ValueError, requests.RequestException): body = None
            detail = body.get("error") if isinstance(body, dict) else None
            text = f"Ollama returned HTTP {response.status_code}"
            raise EngineError(f"{text}: {detail}" if detail else f"{text}.")

    def _request(self, payload, stream):
        try:
            return requests.post(f"{self.base_url}/api/chat", json=payload, stream=stream, timeout=(config.CONNECT_TIMEOUT, config.READ_TIMEOUT))
        except (requests.ConnectionError, requests.Timeout) as err:
            raise self._unreachable() from err

    def chat_stream(self, messages: Sequence[Message], *, options: dict[str, Any] | None = None) -> Iterator[str]:
        response = self._request({"model": self.model, "messages": messages, "stream": True, "think": False, "options": self._options(options)}, True)
        try:
            self._raise_for_status(response)
            try:
                for line in response.iter_lines():
                    if not line: continue
                    data = json.loads(line.decode("utf-8"))
                    if not isinstance(data, dict): raise EngineError("Ollama sent an invalid streaming response.")
                    if "error" in data: raise EngineError(str(data["error"]))
                    if data.get("done"):
                        self._warn_prompt(data); continue
                    message = data.get("message")
                    if not isinstance(message, dict) or not isinstance(message.get("content"), str): raise EngineError("Ollama sent an invalid streaming response.")
                    yield message["content"]
            except (UnicodeDecodeError, json.JSONDecodeError) as err:
                raise EngineError("Ollama sent an invalid streaming response.") from err
            except requests.Timeout as err:
                raise EngineError("Ollama timed out while streaming a reply.") from err
            except requests.ConnectionError as err:
                if err.args and isinstance(err.args[0], ReadTimeoutError): raise EngineError("Ollama timed out while streaming a reply.") from err
                raise self._unreachable() from err
        finally: response.close()

    def chat(self, messages: Sequence[Message], *, response_format: dict[str, Any] | None = None, options: dict[str, Any] | None = None) -> str:
        payload={"model": self.model, "messages": messages, "stream": False, "think": False, "options": self._options(options)}
        if response_format is not None: payload["format"] = response_format
        response = self._request(payload, False)
        try:
            self._raise_for_status(response)
            data=response.json(); message=data.get("message") if isinstance(data, dict) else None
            content=message.get("content") if isinstance(message, dict) else None
            if not isinstance(content, str): raise EngineError("Ollama sent an invalid summary response.")
            return content
        except (ValueError, requests.RequestException) as err:
            raise EngineError("Ollama sent an invalid summary response.") from err
        finally: response.close()

    def list_models(self):
        try: response=requests.get(f"{self.base_url}/api/tags", timeout=(config.CONNECT_TIMEOUT, config.READ_TIMEOUT))
        except (requests.ConnectionError, requests.Timeout) as err: raise self._unreachable() from err
        try:
            self._raise_for_status(response); data=response.json(); models=data.get("models", []) if isinstance(data, dict) else None
            if not isinstance(models, list): raise ValueError
            return [item["name"] for item in models if isinstance(item, dict) and isinstance(item.get("name"), str)]
        except (ValueError, requests.RequestException) as err: raise EngineError("Ollama sent an invalid model list.") from err
        finally: response.close()

    def health(self): self.list_models()

    @staticmethod
    def _warn_prompt(data):
        used=data.get("prompt_eval_count")
        if isinstance(used, int) and used > config.CONTEXT_TOKENS:
            _LOG.warning("Prompt used %d tokens, more than the %d-token context budget.", used, config.CONTEXT_TOKENS)
