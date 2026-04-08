"""Observation tools — small focused queries instead of one giant dump."""

from __future__ import annotations

from typing import Any

from ..obs import summarize_observation
from ..world import (
    classify_tile,
    parse_inventory,
    scan_farm_state,
    summarize_farm_state,
)
from .registry import ToolResult, get_bridge, tool


@tool(
    name="observe",
    description=(
        "看一眼当前的世界状态：地点 / 时间 / 天气 / HP / 体力 / 钱 / 朝向 / 同地点 NPC / 出口列表。"
        "每次决策前调用一次。返回简洁的中文摘要。要看农场作物状态用 check_farm_state；"
        "要看背包用 check_inventory。"
    ),
    parameters={"type": "object", "properties": {}},
)
def observe_handler(_args: dict[str, Any]) -> ToolResult:
    bridge = get_bridge()
    raw = bridge.observe()
    summary = summarize_observation(raw)
    return ToolResult(ok=True, summary=summary)


@tool(
    name="check_farm_state",
    description=(
        "★ 核心农事查询 ★ 扫描你周围一定半径的瓦片，按类别聚合：已开垦/未浇水/作物生长/成熟/杂草/石头等。"
        "做任何农事决策（开垦/浇水/播种/收割）前都该先调一次。返回的是聚合统计，不是逐格列表。"
        "默认半径 8（覆盖周围 ~256 格），够看一片小作物区。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "radius": {
                "type": "integer",
                "minimum": 3,
                "maximum": 16,
                "description": "扫描半径（瓦片数），默认 8",
            }
        },
    },
)
def check_farm_state_handler(args: dict[str, Any]) -> ToolResult:
    radius = int(args.get("radius") or 8)
    bridge = get_bridge()
    raw = bridge.observe()
    location = raw.get("Player", {}).get("Location", "?")

    raw_tiles = bridge.get_surroundings_parsed(size=radius)
    tiles = [classify_tile(t) for t in raw_tiles]
    state = scan_farm_state(location, radius, tiles)
    summary = summarize_farm_state(state)
    return ToolResult(
        ok=True,
        summary=summary,
        data={
            "location": state.location,
            "tilled_dry": state.tilled_dry,
            "tilled_watered": state.tilled_watered,
            "crops_growing": state.crops_growing,
            "crops_mature": state.crops_mature,
            "needs_water": state.needs_water_count,
            "debris_total": state.total_debris,
            "empty_tillable": state.empty_tillable,
        },
    )


@tool(
    name="check_inventory",
    description=(
        "看背包：每件物品的名字、数量、当前装备。比 observe 轻量。"
        "做任何 equip / eat / give_gift / plant_seeds 之前应该先调一次确认你有什么。"
    ),
    parameters={"type": "object", "properties": {}},
)
def check_inventory_handler(_args: dict[str, Any]) -> ToolResult:
    bridge = get_bridge()
    raw = bridge.observe()
    player = raw.get("Player", {})
    items = parse_inventory(player.get("Inventory"))
    current = player.get("CurrentInventory") or {}
    current_item = current.get("CurrentItem") or current.get("currentItem") or "无"

    if not items:
        return ToolResult(ok=True, summary="背包是空的", data={"items": []})

    by_cat: dict[str, list[str]] = {}
    for it in items:
        by_cat.setdefault(it.category, []).append(
            f"{it.name}×{it.quantity}" if it.quantity != 1 else it.name
        )

    lines = [f"[背包 · 当前手持: {current_item}]"]
    for cat in ["tool", "seed", "food", "mineral", "forage", "misc"]:
        if cat in by_cat:
            label = {"tool": "工具", "seed": "种子", "food": "食物", "mineral": "矿物", "forage": "采集", "misc": "杂物"}[cat]
            lines.append(f"  {label}：{', '.join(by_cat[cat])}")

    return ToolResult(
        ok=True,
        summary="\n".join(lines),
        data={
            "current_item": current_item,
            "items": [{"slot": i.slot, "name": i.name, "quantity": i.quantity, "category": i.category} for i in items],
        },
    )
