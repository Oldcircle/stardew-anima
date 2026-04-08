"""Cleanup tools — chop trees, clear weeds, mine stones in an area.

These wrap the same intent-level pattern as the farming tools but are
specialized for "remove a category of debris from the area near me":

  * ``chop_trees_nearby``  — Axe; multi-swing per tree; auto-pickup wood drops
  * ``clear_weeds_nearby`` — Scythe; single-swing per weed
  * ``mine_stones_nearby`` — Pickaxe; single-swing for normal stones, multi
    for big rocks (auto-detected by re-checking the tile after each hit)

All three follow the AI rule: caller specifies *radius* and *max_count*
(both optional), the script does the rest.
"""

from __future__ import annotations

from typing import Any

from ..world import classify_tile
from ..world.tiles import TileKind
from .farming import (
    _act_on_tile,
    _act_until_done,
    _player_state,
    _scan_tiles,
    _walk_pickup_pattern,
)
from .inventory import _equip_by_name
from .registry import ToolResult, get_bridge, tool


def _is_tree_gone(bridge, x: int, y: int) -> bool:
    info = bridge.get_tile_info(x, y)
    if not info:
        return True
    terrain = str(info.get("terrain_at_tile", "")).lower()
    return "tree" not in terrain and "stump" not in terrain


def _is_stone_gone(bridge, x: int, y: int) -> bool:
    info = bridge.get_tile_info(x, y)
    if not info:
        return True
    obj = str(info.get("object_at_tile", "")).lower()
    debris = str(info.get("debris_at_tile", "")).lower()
    return "stone" not in obj and "stone" not in debris and "rock" not in obj


@tool(
    name="chop_trees_nearby",
    description=(
        "★ 砍树 ★ 自动砍倒附近的树并捡起掉落物。脚本：1) 装备斧头 2) 扫描周围 N 格内所有树 "
        "3) 走到每棵树旁边反复砍直到倒下 4) 在树倒下的位置周围转一圈捡木头/种子/树脂。"
        "返回砍了几棵 / 总共挥斧多少次 / 体力消耗 / 跳过几棵（不可达）。"
        "**注意**：基础斧头砍一棵成熟树要 ~10-15 次，体力消耗大。建议 max_count 5 以内。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "radius": {"type": "integer", "minimum": 3, "maximum": 16, "description": "扫描半径，默认 8"},
            "max_count": {"type": "integer", "minimum": 1, "maximum": 20, "description": "最多砍几棵，默认 5"},
        },
    },
)
def chop_trees_nearby_handler(args: dict[str, Any]) -> ToolResult:
    radius = int(args.get("radius") or 8)
    max_count = int(args.get("max_count") or 5)

    bridge = get_bridge()
    if not _equip_by_name("Axe").ok:
        return ToolResult(ok=False, summary="背包里没有斧头", reason="no_axe")

    tiles = _scan_tiles(bridge, radius=radius)
    px, py, _, _ = _player_state(bridge)
    trees = [t for t in tiles if t.kind == TileKind.DEBRIS_TREE]
    # sort by distance from player so we chop close ones first
    trees.sort(key=lambda t: abs(t.x - px) + abs(t.y - py))
    targets = trees[:max_count]
    if not targets:
        return ToolResult(ok=True, summary="周围没有树", data={"chopped": 0, "found": 0})

    chopped = 0
    skipped = 0
    total_swings = 0
    stam_before = float(bridge.observe().get("Player", {}).get("Stamina", 0))

    for tile in targets:
        done, swings = _act_until_done(bridge, tile.x, tile.y, max_swings=20, is_done=_is_tree_gone)
        if done:
            chopped += 1
            total_swings += swings
            # walk a tiny pickup pattern to auto-grab wood drops
            _walk_pickup_pattern(bridge, tile.x, tile.y, radius=1)
        else:
            skipped += 1

    stam_after = float(bridge.observe().get("Player", {}).get("Stamina", 0))
    return ToolResult(
        ok=True,
        summary=(
            f"砍倒 {chopped} 棵树（共 {total_swings} 次斧头），"
            f"体力 {int(stam_before)} → {int(stam_after)}"
            + (f"，跳过 {skipped} 棵不可达" if skipped else "")
        ),
        data={
            "chopped": chopped,
            "found": len(trees),
            "skipped": skipped,
            "total_swings": total_swings,
            "stamina_before": int(stam_before),
            "stamina_after": int(stam_after),
        },
    )


@tool(
    name="clear_weeds_nearby",
    description=(
        "★ 清杂草 ★ 自动用镰刀砍掉附近所有杂草。每株一刀。返回清了几株。"
        "杂草掉落物（混合种子等）在原位生成，本工具会顺便走过去捡。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "radius": {"type": "integer", "minimum": 3, "maximum": 16, "description": "扫描半径，默认 8"},
            "max_count": {"type": "integer", "minimum": 1, "maximum": 100, "description": "最多清几株，默认 30"},
        },
    },
)
def clear_weeds_nearby_handler(args: dict[str, Any]) -> ToolResult:
    radius = int(args.get("radius") or 8)
    max_count = int(args.get("max_count") or 30)

    bridge = get_bridge()
    if not _equip_by_name("Scythe").ok:
        return ToolResult(ok=False, summary="背包里没有镰刀", reason="no_scythe")

    tiles = _scan_tiles(bridge, radius=radius)
    px, py, _, _ = _player_state(bridge)
    weeds = [t for t in tiles if t.kind == TileKind.DEBRIS_WEED]
    weeds.sort(key=lambda t: abs(t.x - px) + abs(t.y - py))
    targets = weeds[:max_count]
    if not targets:
        return ToolResult(ok=True, summary="周围没有杂草", data={"cleared": 0})

    cleared = 0
    skipped = 0
    for tile in targets:
        if _act_on_tile(bridge, tile.x, tile.y):
            cleared += 1
        else:
            skipped += 1

    return ToolResult(
        ok=True,
        summary=f"清掉 {cleared} 株杂草" + (f"（跳过 {skipped} 株不可达）" if skipped else ""),
        data={"cleared": cleared, "found": len(weeds), "skipped": skipped},
    )


@tool(
    name="mine_stones_nearby",
    description=(
        "★ 挖石头 ★ 自动用镐头挖掉附近的石头。普通石头一击碎，大石头需要多击。"
        "脚本会反复挖直到该格变空。返回挖了几块、总共敲了多少次。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "radius": {"type": "integer", "minimum": 3, "maximum": 16, "description": "扫描半径，默认 8"},
            "max_count": {"type": "integer", "minimum": 1, "maximum": 50, "description": "最多挖几块，默认 15"},
        },
    },
)
def mine_stones_nearby_handler(args: dict[str, Any]) -> ToolResult:
    radius = int(args.get("radius") or 8)
    max_count = int(args.get("max_count") or 15)

    bridge = get_bridge()
    if not _equip_by_name("Pickaxe").ok:
        return ToolResult(ok=False, summary="背包里没有镐头", reason="no_pickaxe")

    tiles = _scan_tiles(bridge, radius=radius)
    px, py, _, _ = _player_state(bridge)
    stones = [t for t in tiles if t.kind == TileKind.DEBRIS_STONE]
    stones.sort(key=lambda t: abs(t.x - px) + abs(t.y - py))
    targets = stones[:max_count]
    if not targets:
        return ToolResult(ok=True, summary="周围没有石头", data={"mined": 0})

    mined = 0
    skipped = 0
    total_swings = 0
    for tile in targets:
        done, swings = _act_until_done(bridge, tile.x, tile.y, max_swings=8, is_done=_is_stone_gone)
        if done:
            mined += 1
            total_swings += swings
        else:
            skipped += 1

    return ToolResult(
        ok=True,
        summary=(
            f"挖掉 {mined} 块石头（共 {total_swings} 次敲击）"
            + (f"，跳过 {skipped} 块" if skipped else "")
        ),
        data={"mined": mined, "found": len(stones), "skipped": skipped, "total_swings": total_swings},
    )
