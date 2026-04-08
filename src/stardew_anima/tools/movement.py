"""Movement tools — high-level navigation only.

The intent-level tools (till_area, talk_to, etc.) handle their own internal
movement. These tools cover the cases that don't have a higher-level wrapper:
crossing maps, jumping to a precise tile, or facing a specific direction
right before using a tool.
"""

from __future__ import annotations

from typing import Any

from ..bridge.proxy import parse_direction
from .registry import ToolResult, get_bridge, tool


@tool(
    name="go_to",
    description=(
        "走到一个目标地点（自动跨地图多跳寻路）。target 是地点名（'Town' / 'Beach' / "
        "'Mountain' / 'Forest' / 'BusStop' / 'FarmHouse' / 'SeedShop' / 'Saloon' 等）。"
        "系统知道地图全局拓扑，会自动经过中间地图——例如从 Farm 调 go_to('Town') 会自动 "
        "走 Farm → BusStop → Town。从 observe 的 '出口可去' 看到的是直接出口，但本工具支持任意远的目标。"
    ),
    parameters={
        "type": "object",
        "properties": {"target": {"type": "string", "description": "目标地点名（任意已知地图）"}},
        "required": ["target"],
    },
)
def go_to_handler(args: dict[str, Any]) -> ToolResult:
    target = args.get("target")
    if not target or not isinstance(target, str):
        return ToolResult(ok=False, summary="缺少 target 参数", reason="missing_arg")
    if get_bridge().navigate_chain(target.strip()):
        return ToolResult(ok=True, summary=f"已走到 {target}")
    return ToolResult(
        ok=False,
        summary=f"无法走到 {target}：找不到从当前地图到那里的路径",
        reason="unreachable",
    )


@tool(
    name="go_to_tile",
    description=(
        "在当前地图内走到指定瓦片坐标 (x, y)，自动绕开障碍。"
        "**很少用到**——大多数任务用 till_area / talk_to / go_to 等高层工具就够了，"
        "只在需要精确定位（例如走到某个特定的水井边）时才用本工具。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "x": {"type": "integer", "description": "目标瓦片 X"},
            "y": {"type": "integer", "description": "目标瓦片 Y"},
        },
        "required": ["x", "y"],
    },
)
def go_to_tile_handler(args: dict[str, Any]) -> ToolResult:
    try:
        x = int(args["x"])
        y = int(args["y"])
    except (KeyError, TypeError, ValueError):
        return ToolResult(ok=False, summary="x/y 必须是整数", reason="missing_arg")
    if get_bridge().move_to_tile(x, y):
        return ToolResult(ok=True, summary=f"已寻路到 ({x}, {y})")
    return ToolResult(ok=False, summary=f"寻路到 ({x}, {y}) 失败", reason="path_blocked")


@tool(
    name="face",
    description=(
        "**Escape hatch** — 仅在高层工具没覆盖、需要手动转向时调用。"
        "till_area / harvest_all / talk_to 等高层工具会自动处理朝向，绝大多数情况下不需要本工具。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "direction": {"type": "string", "enum": ["north", "east", "south", "west"]}
        },
        "required": ["direction"],
    },
)
def face_handler(args: dict[str, Any]) -> ToolResult:
    direction = args.get("direction")
    if direction is None:
        return ToolResult(ok=False, summary="缺少 direction", reason="missing_arg")
    try:
        d = parse_direction(direction)
    except ValueError as e:
        return ToolResult(ok=False, summary=str(e), reason="bad_direction")
    get_bridge().face(d)
    return ToolResult(ok=True, summary=f"已转向 {direction}")
