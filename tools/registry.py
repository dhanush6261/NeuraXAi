"""Tool definitions in a small MCP-compatible shape."""

from dataclasses import dataclass
from typing import Callable

from safety.policy import SafetyTier


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    input_schema: dict
    tier: SafetyTier
    handler: Callable


class ToolRegistry:
    def __init__(self):
        self._tools = {}

    def register(self, tool):
        if tool.name in self._tools:
            raise ValueError(f"tool already registered: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name):
        return self._tools.get(name)

    def definitions(self):
        """Return model-facing definitions without Python handlers."""
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "input_schema": tool.input_schema,
                "safety_tier": tool.tier.value,
            }
            for tool in self._tools.values()
        ]
