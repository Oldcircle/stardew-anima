"""Lightweight tool registry.

Inspired by anima's ``ActionDefinition`` pattern: each tool ships its own
JSON-Schema, description, and a callable handler. The MCP server iterates
the registry to publish tools, so adding a new tool means writing one file
plus an `@register` decorator — no central wiring.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from ..bridge import ToolResult, get_bridge

ToolHandler = Callable[[dict[str, Any]], ToolResult]


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]   # JSON schema
    handler: ToolHandler


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"tool {tool.name!r} already registered")
        self._tools[tool.name] = tool

    def all(self) -> list[Tool]:
        return list(self._tools.values())

    def get(self, name: str) -> Tool:
        if name not in self._tools:
            raise KeyError(f"unknown tool {name!r}")
        return self._tools[name]

    def call(self, name: str, args: dict[str, Any] | None = None) -> ToolResult:
        return self.get(name).handler(args or {})

    def clear(self) -> None:
        """Test seam: wipe registry between tests."""
        self._tools.clear()


registry = ToolRegistry()


def tool(
    name: str,
    description: str,
    parameters: dict[str, Any] | None = None,
) -> Callable[[ToolHandler], ToolHandler]:
    """Decorator: register a function as a semantic tool."""

    def deco(fn: ToolHandler) -> ToolHandler:
        registry.register(
            Tool(
                name=name,
                description=description,
                parameters=parameters or {"type": "object", "properties": {}},
                handler=fn,
            )
        )
        return fn

    return deco


# Re-export so tools can `from .registry import tool, get_bridge, ToolResult`
__all__ = ["Tool", "ToolRegistry", "registry", "tool", "get_bridge", "ToolResult"]
