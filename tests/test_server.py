"""Smoke test for the MCP server: build it, list tools, call one through the
registry path. We don't spin up stdio — that's covered in Phase 2 live tests."""

import json

import pytest


def test_build_server_or_skip():
    pytest.importorskip("mcp")
    from stardew_anima.server.__main__ import build_server

    server = build_server()
    assert server is not None


def test_tool_result_serialization(bridge, fake_proxy):
    """The server wraps registry results in JSON. Verify shape is stable."""
    from stardew_anima.tools.registry import registry

    fake_proxy.observe_returns = {"Player": {"Location": "Town", "Health": 50, "Stamina": 30, "Money": 0, "Inventory": []}}
    res = registry.call("observe")
    payload = json.dumps(res.to_dict(), ensure_ascii=False)
    parsed = json.loads(payload)
    assert parsed["ok"] is True
    assert "summary" in parsed
    assert "Town" in parsed["summary"]
