"""Provider-neutral model engine contract."""

from abc import ABC, abstractmethod
from collections.abc import Iterator, Sequence
from typing import Any


Message = dict[str, str]


class EngineError(Exception):
    """A model-engine error that is safe to show in the chat UI."""


class Engine(ABC):
    """Small provider-neutral surface used by chat and internal AI work."""

    @abstractmethod
    def chat_stream(
        self,
        messages: Sequence[Message],
        *,
        options: dict[str, Any] | None = None,
        metrics: dict[str, Any] | None = None,
    ) -> Iterator[str]:
        """Yield a streamed assistant reply; fill ``metrics`` with aggregate stats if given."""

    def for_model(self, model: str) -> "Engine":
        """Return an engine that serves *model*.

        Engines without per-request model choice (such as test fakes) return
        themselves.
        """
        return self

    @abstractmethod
    def chat(
        self,
        messages: Sequence[Message],
        *,
        response_format: dict[str, Any] | None = None,
        options: dict[str, Any] | None = None,
    ) -> str:
        """Return one complete assistant reply."""

    @abstractmethod
    def health(self) -> None:
        """Raise EngineError when the engine cannot serve chat requests."""

    @abstractmethod
    def list_models(self) -> list[str]:
        """Return installed model identifiers known to this engine."""

    def embed(self, texts: Sequence[str], *, model: str | None = None) -> list[list[float]]:
        """Return embedding vectors for *texts*, or raise EngineError if unsupported."""
        raise EngineError("Embeddings are not supported by this engine.")
