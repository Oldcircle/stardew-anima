"""Inventory tools — equip / discard by item name (no slot indices)."""

from __future__ import annotations

from typing import Any

from ..world import find_item_slot, parse_inventory
from .registry import ToolResult, get_bridge, tool


def _equip_by_name(item_name: str) -> ToolResult:
    """Helper used by other tools to silently swap equipment."""
    bridge = get_bridge()
    raw = bridge.observe()
    inv = parse_inventory(raw.get("Player", {}).get("Inventory"))
    item = find_item_slot(inv, item_name)
    if item is None:
        return ToolResult(
            ok=False,
            summary=f"背包里没有 '{item_name}'",
            reason="item_not_found",
            data={"requested": item_name},
        )
    bridge.select_slot(item.slot)
    return ToolResult(
        ok=True,
        summary=f"已装备 {item.name}（槽位 {item.slot}）",
        data={"slot": item.slot, "name": item.name},
    )


@tool(
    name="equip",
    description=(
        "把背包里的某个物品/工具拿到手上。按名字找——'Hoe' / 'Watering Can' / 'Pickaxe' / "
        "'Parsnip Seeds' 都行，不需要槽位编号。模糊匹配（前缀/子串）也可以。"
        "几乎所有高层工具（till_area / water_all / plant_seeds / give_gift / eat）会自动 equip，"
        "**只在高层工具不覆盖时手动调用本工具**。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "item_name": {"type": "string", "description": "物品名（'Hoe' / 'Parsnip Seeds' 等）"}
        },
        "required": ["item_name"],
    },
)
def equip_handler(args: dict[str, Any]) -> ToolResult:
    name = args.get("item_name")
    if not name or not isinstance(name, str):
        return ToolResult(ok=False, summary="缺少 item_name 参数", reason="missing_arg")
    return _equip_by_name(name)
