"""MCP stdio server entry point.

Run with::

    uv run python -m stardew_anima.server

The MCP SDK is imported lazily so unit tests can build a server instance
without having ``mcp`` installed in CI-only environments.
"""

from __future__ import annotations

import asyncio
import json
import logging

from ..tools import registry  # noqa: F401  (registers tools on import)
from ..tools.registry import registry as tool_registry

logger = logging.getLogger("stardew_anima.server")


def build_server():
    """Build a configured ``mcp.server.Server`` ready to run."""
    from mcp.server import Server
    from mcp.types import TextContent, Tool as MCPTool

    server: Server = Server("stardew-anima")

    @server.list_tools()
    async def list_tools() -> list[MCPTool]:  # type: ignore[misc]
        return [
            MCPTool(
                name=t.name,
                description=t.description,
                inputSchema=t.parameters,
            )
            for t in tool_registry.all()
        ]

    @server.call_tool()
    async def call_tool(name: str, arguments: dict | None) -> list[TextContent]:  # type: ignore[misc]
        try:
            result = tool_registry.call(name, arguments or {})
            payload = result.to_dict()
        except KeyError:
            payload = {"ok": False, "summary": f"unknown tool {name!r}", "reason": "unknown_tool"}
        except Exception as e:  # noqa: BLE001
            logger.exception("tool %s failed", name)
            payload = {"ok": False, "summary": f"tool crashed: {e}", "reason": "exception"}
        return [TextContent(type="text", text=json.dumps(payload, ensure_ascii=False))]

    return server


async def _run() -> None:
    from mcp.server.stdio import stdio_server

    server = build_server()
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    asyncio.run(_run())


if __name__ == "__main__":
    main()
