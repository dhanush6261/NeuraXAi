"""Short-lived, single-use approvals for sensitive (T2) actions."""

import secrets
import time

from .policy import SafetyTier


class ApprovalGate:
    def __init__(self, *, ttl_seconds=60, clock=time.monotonic):
        self.ttl_seconds = ttl_seconds
        self.clock = clock
        self._requests = {}

    def request(self, tool, arguments, tier=SafetyTier.T2):
        if SafetyTier(tier) is not SafetyTier.T2:
            raise ValueError("only T2 actions can request approval")
        token = secrets.token_urlsafe(24)
        self._requests[token] = {
            "tool": tool,
            "arguments": arguments,
            "expires": self.clock() + self.ttl_seconds,
            "approved": False,
        }
        return token

    def approve(self, token):
        request = self._requests.get(token)
        if request is None or request["expires"] <= self.clock():
            return False
        request["approved"] = True
        return True

    def consume(self, token, tool, arguments):
        request = self._requests.pop(token, None)
        if request is None or request["expires"] <= self.clock():
            return False
        return bool(request["approved"] and request["tool"] == tool and request["arguments"] == arguments)
