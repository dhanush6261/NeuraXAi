"""Bounded concurrency limiter and request queue for local/LAN LLM streaming."""

from __future__ import annotations

import threading
import time

from core import config


class QueueFullError(RuntimeError):
    """Raised when the bounded waiting queue is full."""


class QueueTimeoutError(TimeoutError):
    """Raised when a request waits longer than the configured queue timeout."""


class LLMConcurrencyLimiter:
    """Thread-safe bounded semaphore + waiting queue for LLM inference calls."""

    def __init__(
        self,
        max_concurrent: int | None = None,
        max_queue: int | None = None,
        default_timeout: float | None = None,
    ) -> None:
        self._cond = threading.Condition()
        self._max_concurrent_override = max_concurrent
        self._max_queue_override = max_queue
        self._default_timeout_override = default_timeout
        self._active = 0
        self._waiting = 0
        self._total_served = 0
        self._total_rejected = 0
        self._total_timed_out = 0

    @property
    def max_concurrent(self) -> int:
        if self._max_concurrent_override is not None:
            return max(1, int(self._max_concurrent_override))
        return max(1, int(config.LLM_MAX_CONCURRENT))

    @property
    def max_queue(self) -> int:
        if self._max_queue_override is not None:
            return max(0, int(self._max_queue_override))
        return max(0, int(config.LLM_MAX_QUEUE))

    @property
    def default_timeout(self) -> float:
        if self._default_timeout_override is not None:
            return max(0.05, float(self._default_timeout_override))
        return max(0.5, float(config.LLM_QUEUE_TIMEOUT_S))

    def acquire(self, timeout: float | None = None) -> None:
        wait_timeout = self.default_timeout if timeout is None else max(0.01, float(timeout))
        deadline = time.monotonic() + wait_timeout
        with self._cond:
            if self._active < self.max_concurrent:
                self._active += 1
                return
            if self._waiting >= self.max_queue:
                self._total_rejected += 1
                raise QueueFullError("AI server is busy (queue full). Please retry in a few seconds.")
            self._waiting += 1
            try:
                while self._active >= self.max_concurrent:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        self._total_timed_out += 1
                        raise QueueTimeoutError("Timed out waiting for an AI slot. Please retry.")
                    self._cond.wait(timeout=remaining)
                self._active += 1
            finally:
                self._waiting = max(0, self._waiting - 1)

    def release(self) -> None:
        with self._cond:
            if self._active > 0:
                self._active -= 1
                self._total_served += 1
            self._cond.notify()

    def status(self) -> dict:
        with self._cond:
            return {
                "active": self._active,
                "waiting": self._waiting,
                "max_concurrent": self.max_concurrent,
                "max_queue": self.max_queue,
                "total_served": self._total_served,
                "total_rejected": self._total_rejected,
                "total_timed_out": self._total_timed_out,
            }


_DEFAULT_LIMITER = LLMConcurrencyLimiter()


def get_limiter() -> LLMConcurrencyLimiter:
    return _DEFAULT_LIMITER


def queue_status() -> dict:
    return _DEFAULT_LIMITER.status()
