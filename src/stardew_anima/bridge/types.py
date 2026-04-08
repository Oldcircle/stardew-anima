"""Shared types for tool results."""

from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class ToolResult:
    """Structured result returned by every semantic tool.

    LLM-readable summary in `summary`. Machine-readable details in `data`.
    On failure, `reason` is a short enum-like code (e.g. ``stamina_too_low``).
    """

    ok: bool
    summary: str
    data: dict[str, Any] = field(default_factory=dict)
    reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        if self.reason is None:
            d.pop("reason")
        if not self.data:
            d.pop("data")
        return d
