"""Survival tools — eat, sleep."""

from __future__ import annotations

from typing import Any

from .inventory import _equip_by_name
from .registry import ToolResult, get_bridge, tool


@tool(
    name="eat",
    description=(
        "从背包里吃一个食物补充体力/HP。脚本会自动 equip 食物再使用。"
        "适用于早上感觉体力不够时、农活做到一半时。返回吃掉了什么 + 体力变化。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "item_name": {"type": "string", "description": "食物名（'Bread' / 'Salad' / 'Field Snack' 等）"}
        },
        "required": ["item_name"],
    },
)
def eat_handler(args: dict[str, Any]) -> ToolResult:
    name = args.get("item_name")
    if not name or not isinstance(name, str):
        return ToolResult(ok=False, summary="缺少 item_name 参数", reason="missing_arg")

    bridge = get_bridge()
    before = bridge.observe().get("Player", {})
    stam_before = float(before.get("Stamina", 0))

    equip_res = _equip_by_name(name)
    if not equip_res.ok:
        return equip_res

    bridge.use()  # eat the held item

    after = bridge.observe().get("Player", {})
    stam_after = float(after.get("Stamina", 0))
    delta = int(stam_after - stam_before)

    return ToolResult(
        ok=True,
        summary=f"吃了 {name}，体力 {int(stam_before)} → {int(stam_after)} (+{delta})",
        data={"stamina_before": int(stam_before), "stamina_after": int(stam_after), "delta": delta},
    )


@tool(
    name="sleep_until_morning",
    description=(
        "回家上床睡觉，跳到第二天早上 6:00。脚本：1) 跨地图回 FarmHouse 2) 走到床边 3) 交互入睡。"
        "**必须**确保你在外面时调用这个工具——它会自动找回家的路。返回隔天早上的状态摘要。"
    ),
    parameters={"type": "object", "properties": {}},
)
def sleep_handler(_args: dict[str, Any]) -> ToolResult:
    bridge = get_bridge()
    obs = bridge.observe()
    location = obs.get("Player", {}).get("Location", "")

    # Step 1: get to the FarmHouse interior. navigate_chain handles both the
    # cross-map walk and the FarmHouse door interact (registered in DOOR_ENTRIES).
    if location != "FarmHouse":
        if not bridge.navigate_chain("FarmHouse"):
            return ToolResult(
                ok=False,
                summary=f"无法从 {location} 回到农舍",
                reason="cannot_enter_house",
            )

    # Step 2: walk to a known bed location inside the starter FarmHouse.
    # Vanilla starter FarmHouse bed is around tile (10, 9). Pathfind there
    # and then interact upward (north) toward the pillow tile.
    bridge.move_to_tile(10, 9)

    # Step 3: face north and interact to trigger the sleep prompt
    bridge.face("north")
    bridge.proxy.interact(0)

    # Step 4: pick "Yes" on the sleep dialog
    bridge.choose_option(0, None, None)

    return ToolResult(
        ok=True,
        summary="已上床睡觉，跳到第二天早上",
        data={"slept": True},
    )
