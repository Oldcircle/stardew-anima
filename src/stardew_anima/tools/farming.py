"""Farming tools — high-level intent, script does the legwork.

Each tool follows the same pattern:

  1. observe → know where the player is + which tiles are nearby
  2. classify tiles → see which fit the intent
  3. for each target tile:
       a. auto-equip the right tool / clear blocking debris
       b. walk there
       c. face it
       d. use
  4. return aggregated result + any partial-completion reason

The AI never has to think about face/step/use directly.
"""

from __future__ import annotations

from typing import Any

from ..bridge.proxy import parse_direction
from ..world import (
    Tile,
    TileKind,
    classify_tile,
    parse_inventory,
    tiles_in_facing_rect,
)
from ..world.inventory import find_item_slot
from .inventory import _equip_by_name
from .registry import ToolResult, get_bridge, tool

# Stamina cost estimates (very approximate; real game varies by tool tier).
# Used to bail out of batch operations early so the player doesn't pass out.
_STAMINA_PER_HOE = 2
_STAMINA_PER_WATER = 2
_STAMINA_FLOOR = 5  # below this, stop and report partial


def _player_state(bridge) -> tuple[int, int, int, float]:
    """Return (x, y, facing, stamina) from a fresh observe."""
    obs = bridge.observe()
    p = obs.get("Player", {})
    pos = p.get("Position") or {}
    x = int(pos.get("X", 0))
    y = int(pos.get("Y", 0))
    facing = int(p.get("FacingDirection", 2))
    stamina = float(p.get("Stamina", 0))
    return x, y, facing, stamina


def _direction_to_neighbor(from_x: int, from_y: int, to_x: int, to_y: int) -> int | None:
    """Which compass direction code (0..3) faces (to_x, to_y) from (from_x, from_y)?
    Returns None if not orthogonally adjacent."""
    dx = to_x - from_x
    dy = to_y - from_y
    if dx == 0 and dy == -1:
        return 0  # north
    if dx == 1 and dy == 0:
        return 1  # east
    if dx == 0 and dy == 1:
        return 2  # south
    if dx == -1 and dy == 0:
        return 3  # west
    return None


def _walk_adjacent_to(bridge, target_x: int, target_y: int) -> bool:
    """Pathfind so the player ends up adjacent to (target_x, target_y).

    StarDojo's auto-pathing wants a destination tile that is itself walkable,
    so we try the four orthogonal neighbors of the target. Returns True if
    we end up adjacent (or already adjacent), False otherwise.
    """
    px, py, _, _ = _player_state(bridge)
    if abs(px - target_x) + abs(py - target_y) == 1:
        return True
    for dx, dy in [(0, -1), (1, 0), (0, 1), (-1, 0)]:
        if bridge.move_to_tile(target_x + dx, target_y + dy):
            return True
    return False


def _act_on_tile(bridge, target_x: int, target_y: int) -> bool:
    """Walk adjacent to a tile, face it, and `use` the currently equipped tool.
    Returns True on success, False if we couldn't reach or face it."""
    if not _walk_adjacent_to(bridge, target_x, target_y):
        return False
    px, py, _, _ = _player_state(bridge)
    facing = _direction_to_neighbor(px, py, target_x, target_y)
    if facing is None:
        return False
    bridge.face(facing)
    bridge.use()
    return True


def _act_until_done(
    bridge,
    target_x: int,
    target_y: int,
    max_swings: int,
    is_done,
) -> tuple[bool, int]:
    """Repeatedly use the equipped tool on a tile until ``is_done`` returns True.

    For multi-hit obstacles like trees and big rocks: walk adjacent + face once,
    then keep swinging until the predicate says we're done (or we exceed
    ``max_swings``).

    Returns ``(done, swings_used)``.
    """
    import time as _t

    if not _walk_adjacent_to(bridge, target_x, target_y):
        return False, 0
    px, py, _, _ = _player_state(bridge)
    facing = _direction_to_neighbor(px, py, target_x, target_y)
    if facing is None:
        return False, 0
    bridge.face(facing)

    for swing in range(max_swings):
        bridge.use()
        _t.sleep(0.4)  # let the tool animation finish so the next get_tile_info is fresh
        if is_done(bridge, target_x, target_y):
            return True, swing + 1
    return False, max_swings


def _walk_pickup_pattern(bridge, cx: int, cy: int, radius: int = 1) -> int:
    """Walk over a small cross-pattern around (cx, cy) so the player auto-picks
    up any ground items the game dropped there. Returns the number of tiles
    successfully walked to."""
    visited = 0
    offsets = [(0, 0)]
    for r in range(1, radius + 1):
        offsets += [(-r, 0), (r, 0), (0, -r), (0, r)]
    for dx, dy in offsets:
        if bridge.move_to_tile(cx + dx, cy + dy):
            visited += 1
    return visited


def _scan_tiles(bridge, radius: int = 8) -> list[Tile]:
    raw = bridge.get_surroundings_parsed(size=radius)
    return [classify_tile(t) for t in raw]


# ---------------------------------------------------------------------------
# till_area
# ---------------------------------------------------------------------------


@tool(
    name="till_area",
    description=(
        "★ 农事核心 ★ 在你**面前**锄出一片矩形地块。脚本会自动："
        "1) 装备锄头 2) 遇到杂草/树枝/石头先切换镰刀/斧头/镐头清掉 3) 锄出可种植土壤。"
        "矩形从你正前方那一格开始，沿你的朝向延伸 height 格深度，宽度 width 格（左右居中）。"
        "调用前要先 face 朝向你想锄的方向（默认朝南）。"
        "返回锄了几格、清了几堆障碍、跳过了几格（不可锄的）、剩余体力。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "width": {"type": "integer", "minimum": 1, "maximum": 10, "description": "矩形宽度（格）"},
            "height": {"type": "integer", "minimum": 1, "maximum": 10, "description": "矩形深度（沿你朝向延伸几格）"},
        },
        "required": ["width", "height"],
    },
)
def till_area_handler(args: dict[str, Any]) -> ToolResult:
    try:
        width = int(args["width"])
        height = int(args["height"])
    except (KeyError, TypeError, ValueError):
        return ToolResult(ok=False, summary="width/height 必须是整数", reason="missing_arg")

    bridge = get_bridge()
    px, py, facing, stamina = _player_state(bridge)
    rect = tiles_in_facing_rect(px, py, facing, width, height)
    if not rect:
        return ToolResult(ok=False, summary="目标区域为空", reason="empty_rect")

    # Cover the whole rect with one big surroundings scan.
    scan_radius = max(width, height) + 4
    by_pos = {(t.x, t.y): t for t in _scan_tiles(bridge, radius=scan_radius)}

    tilled = 0
    cleared = 0
    blocked = 0
    stopped_reason: str | None = None

    for tx, ty in rect:
        if stamina <= _STAMINA_FLOOR:
            stopped_reason = "low_stamina"
            break

        tile = by_pos.get((tx, ty))
        if tile is None:
            # not in our scan window — try get_tile_info
            raw = bridge.get_tile_info(tx, ty)
            tile = classify_tile(raw) if raw else None

        if tile is None or tile.kind == TileKind.OBSTACLE:
            blocked += 1
            continue

        # already a tilled tile or crop → don't re-till, but don't count as blocked
        if tile.kind in {
            TileKind.TILLED_DRY,
            TileKind.TILLED_WATERED,
            TileKind.CROP_GROWING,
            TileKind.CROP_MATURE,
        }:
            continue

        # clear debris first
        if tile.has_debris:
            tool_name = {
                TileKind.DEBRIS_WEED: "Scythe",
                TileKind.DEBRIS_TWIG: "Axe",
                TileKind.DEBRIS_STONE: "Pickaxe",
                TileKind.DEBRIS_TREE: "Axe",
            }[tile.kind]
            equip_res = _equip_by_name(tool_name)
            if not equip_res.ok:
                blocked += 1
                continue
            if _act_on_tile(bridge, tx, ty):
                cleared += 1
                stamina -= _STAMINA_PER_HOE
            else:
                blocked += 1
                continue

        # now till
        equip_res = _equip_by_name("Hoe")
        if not equip_res.ok:
            return ToolResult(
                ok=False,
                summary="背包里找不到锄头（Hoe），无法开垦",
                reason="no_hoe",
                data={"tilled": tilled, "cleared": cleared, "blocked": blocked},
            )
        if _act_on_tile(bridge, tx, ty):
            tilled += 1
            stamina -= _STAMINA_PER_HOE
        else:
            blocked += 1

    summary_lines = [f"已开垦 {tilled} 格"]
    if cleared:
        summary_lines.append(f"清理障碍 {cleared} 处")
    if blocked:
        summary_lines.append(f"跳过/不可达 {blocked} 格")
    if stopped_reason == "low_stamina":
        summary_lines.append(f"⚠️ 体力不足提前停止（剩余 {int(stamina)}）")

    return ToolResult(
        ok=True,
        summary="，".join(summary_lines),
        data={
            "tilled": tilled,
            "cleared": cleared,
            "blocked": blocked,
            "stamina_remaining": int(stamina),
            "partial": stopped_reason is not None,
            "stopped": stopped_reason,
        },
    )


# ---------------------------------------------------------------------------
# water_all
# ---------------------------------------------------------------------------


@tool(
    name="water_all",
    description=(
        "★ 农事 ★ 自动浇水所有 '已开垦但未浇水' 的地（包括已种作物的）。"
        "脚本：1) 装备浇壶 2) 扫周围所有需要浇水的格子 3) 一格一格走过去浇 4) 完成。"
        "**注意**：如果体力不足，会提前停下并返回 partial=true，由你决定下一步（吃东西/睡觉/继续）。"
        "**不会自动补水**——本期实现简化版，假设浇壶水量足够当前批次。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "radius": {
                "type": "integer",
                "minimum": 3,
                "maximum": 16,
                "description": "扫描半径（默认 10）",
            }
        },
    },
)
def water_all_handler(args: dict[str, Any]) -> ToolResult:
    radius = int(args.get("radius") or 10)
    bridge = get_bridge()

    equip_res = _equip_by_name("Watering Can")
    if not equip_res.ok:
        return ToolResult(ok=False, summary="背包里没有浇壶", reason="no_watering_can")

    tiles = _scan_tiles(bridge, radius=radius)
    targets = [t for t in tiles if t.needs_water]
    if not targets:
        return ToolResult(ok=True, summary="没有需要浇水的地", data={"watered": 0})

    watered = 0
    skipped = 0
    stopped_reason: str | None = None

    for t in targets:
        _, _, _, stamina = _player_state(bridge)
        if stamina <= _STAMINA_FLOOR:
            stopped_reason = "low_stamina"
            break
        if _act_on_tile(bridge, t.x, t.y):
            watered += 1
        else:
            skipped += 1

    _, _, _, final_stamina = _player_state(bridge)

    summary = f"浇水 {watered} 格"
    if skipped:
        summary += f"，{skipped} 格不可达"
    if stopped_reason == "low_stamina":
        summary += f"（⚠️ 体力不足提前停止，剩余 {int(final_stamina)}，还有 {len(targets) - watered - skipped} 格未浇）"

    return ToolResult(
        ok=True,
        summary=summary,
        data={
            "watered": watered,
            "skipped": skipped,
            "remaining": len(targets) - watered - skipped,
            "stamina_remaining": int(final_stamina),
            "partial": stopped_reason is not None,
            "stopped": stopped_reason,
        },
    )


# ---------------------------------------------------------------------------
# plant_seeds
# ---------------------------------------------------------------------------


@tool(
    name="plant_seeds",
    description=(
        "★ 农事 ★ 自动在所有 '已开垦但未播种' 的格子上播种指定种子。"
        "脚本：1) 装备种子（按名字找）2) 扫周围已开垦空地 3) 走过去播种 4) 种到种子用完或没空地为止。"
        "返回种了几格、剩余几粒种子、剩余几格空地。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "seed_name": {
                "type": "string",
                "description": "种子名（'Parsnip Seeds' / 'Potato Seeds' / 'Cauliflower Seeds' 等）",
            },
            "radius": {"type": "integer", "minimum": 3, "maximum": 16, "description": "扫描半径，默认 10"},
        },
        "required": ["seed_name"],
    },
)
def plant_seeds_handler(args: dict[str, Any]) -> ToolResult:
    seed_name = args.get("seed_name")
    if not seed_name or not isinstance(seed_name, str):
        return ToolResult(ok=False, summary="缺少 seed_name 参数", reason="missing_arg")

    radius = int(args.get("radius") or 10)
    bridge = get_bridge()

    raw = bridge.observe()
    inv = parse_inventory(raw.get("Player", {}).get("Inventory"))
    seed = find_item_slot(inv, seed_name)
    if seed is None:
        return ToolResult(ok=False, summary=f"背包里没有 '{seed_name}'", reason="no_seeds")

    bridge.select_slot(seed.slot)
    seeds_left = seed.quantity

    tiles = _scan_tiles(bridge, radius=radius)
    targets = [t for t in tiles if t.kind == TileKind.TILLED_DRY or t.kind == TileKind.TILLED_WATERED]
    if not targets:
        return ToolResult(ok=True, summary="没有可种的开垦地", data={"planted": 0, "remaining_seeds": seeds_left})

    planted = 0
    skipped = 0
    for t in targets:
        if seeds_left <= 0:
            break
        if _act_on_tile(bridge, t.x, t.y):
            planted += 1
            seeds_left -= 1
        else:
            skipped += 1

    summary = f"播种 {planted} 株 {seed.name}"
    if seeds_left == 0 and len(targets) > planted:
        summary += f"（种子用完，还剩 {len(targets) - planted - skipped} 格空地）"
    elif skipped:
        summary += f"，{skipped} 格不可达"

    return ToolResult(
        ok=True,
        summary=summary,
        data={
            "planted": planted,
            "remaining_seeds": seeds_left,
            "skipped": skipped,
            "remaining_tiles": len(targets) - planted - skipped,
        },
    )


# ---------------------------------------------------------------------------
# harvest_all
# ---------------------------------------------------------------------------


@tool(
    name="harvest_all",
    description=(
        "★ 农事 ★ 自动收割所有成熟作物。脚本扫周围所有 '成熟可收' 状态的作物，逐一走过去收。"
        "不需要装备工具——徒手收即可。返回每种作物收了多少。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "radius": {"type": "integer", "minimum": 3, "maximum": 16, "description": "扫描半径，默认 10"}
        },
    },
)
def harvest_all_handler(args: dict[str, Any]) -> ToolResult:
    radius = int(args.get("radius") or 10)
    bridge = get_bridge()

    tiles = _scan_tiles(bridge, radius=radius)
    targets = [t for t in tiles if t.is_mature_crop]
    if not targets:
        return ToolResult(ok=True, summary="没有成熟可收的作物", data={"harvested": 0})

    harvested = 0
    skipped = 0
    for t in targets:
        if _act_on_tile(bridge, t.x, t.y):
            harvested += 1
        else:
            skipped += 1

    summary = f"收获 {harvested} 株作物"
    if skipped:
        summary += f"（{skipped} 株不可达）"

    return ToolResult(
        ok=True,
        summary=summary,
        data={"harvested": harvested, "skipped": skipped},
    )
