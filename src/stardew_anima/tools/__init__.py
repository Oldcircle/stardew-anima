"""Semantic tool layer — what the LLM actually sees.

Importing this module triggers all tool modules to register themselves with
the registry, so the MCP server only needs to ``import stardew_anima.tools``.
"""

from .registry import Tool, ToolRegistry, registry
from . import (  # noqa: F401  (register on import)
    observe,
    farm_overview,
    movement,
    inventory,
    farming,
    cleanup,
    fishing,
    survival,
    social,
    economy,
    knowledge,
)

__all__ = ["Tool", "ToolRegistry", "registry"]
