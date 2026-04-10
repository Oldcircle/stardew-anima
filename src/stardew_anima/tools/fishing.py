"""Fishing tools — cast a rod, wait, hook, report.

Design rule (from STATUS.md): **success is not guaranteed**. Failure is OK,
the contract is just to return a clear ``reason`` so the AI can decide what
to do next (re-cast, walk to a different shore, give up, ...).

Two tools:

  * ``fish_one_catch(direction)`` — single attempt at the water tile in the
    given compass direction. Equips a rod, faces, casts, polls, hooks, and
    diffs the inventory to detect a catch.
  * ``fish_at_location(max_attempts)`` — finds water nearby, walks to a
    shore tile, then loops ``fish_one_catch`` up to ``max_attempts``.

The minigame outcome is left to the game — we don't patch the BobberBar.
We send a ``use`` partway through, which in vanilla Stardew "tugs" the rod
and may slightly nudge the catch zone, but is not required.
"""

from __future__ import annotations

import time as _t
from typing import Any

from ..bridge.proxy import parse_direction
from ..world import classify_tile, parse_inventory
from ..world.tiles import TileKind
from .farming import (
    _direction_to_neighbor,
    _player_state,
    _scan_tiles,
    _walk_adjacent_to,
)
from .inventory import _equip_by_name
from .registry import ToolResult, get_bridge, tool


# Rod names in Stardew, ordered worst → best.
_ROD_NAMES = ("Bamboo Pole", "Training Rod", "Fiberglass Rod", "Iridium Rod")

# Polling knobs. Tests can monkey-patch ``_t.sleep`` to skip waits.
# Stardew fishing has a very short "!" bite window (~0.5s) — too short to
# catch by polling observe. Instead we spam ``use`` continuously after the
# cast: each call is a no-op until the bite, then it auto-hooks.
_CAST_WAIT_POLLS = 12       # ~6s — wait for the bobber to land + bite
_HOOK_WAIT_POLLS = 24       # ~12s — wait for minigame to resolve
_POLL_INTERVAL = 0.5
_SPAM_USE_COUNT = 30        # ~15s of "!"-window coverage at 0.5s intervals
_SPAM_USE_INTERVAL = 0.5


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _equip_any_rod() -> tuple[bool, str | None]:
    """Try to equip any fishing rod the player owns. Returns (ok, name)."""
    for rod in _ROD_NAMES:
        res = _equip_by_name(rod)
        if res.ok:
            return True, rod
    return False, None


def _inventory_counts(bridge) -> dict[str, int]:
    raw = bridge.observe()
    inv = parse_inventory(raw.get("Player", {}).get("Inventory"))
    out: dict[str, int] = {}
    for it in inv:
        out[it.name] = out.get(it.name, 0) + it.quantity
    return out


def _menu_open(bridge) -> bool:
    """Best-effort: is *any* menu currently open in the game?

    StarDojo's observe blob may expose this under ``Menu`` / ``ActiveMenu``
    / ``CurrentMenu``. We accept any of them being a non-empty value.
    """
    obs = bridge.observe()
    for key in ("Menu", "ActiveMenu", "CurrentMenu"):
        v = obs.get(key)
        if v:
            return True
    return False


def _diff_new_items(before: dict[str, int], after: dict[str, int]) -> list[tuple[str, int]]:
    """Return [(name, gained_qty)] for items whose count went up."""
    out = []
    for name, qty in after.items():
        delta = qty - before.get(name, 0)
        if delta > 0:
            out.append((name, delta))
    return out


def _looks_like_fish(name: str) -> bool:
    """Heuristic: did we just catch something fishy?

    We accept anything that wasn't already in the rod/seed/tool list. The
    real game returns dozens of fish names; rather than enumerate them we
    just exclude obvious non-fish (junk like Trash, Seaweed, Driftwood are
    *also* valid fishing outcomes and we want to surface them too).
    """
    n = name.lower()
    if any(rod.lower() in n for rod in _ROD_NAMES):
        return False
    if "seed" in n or "sapling" in n:
        return False
    return True


def _find_water_tiles(bridge, radius: int = 6) -> list:
    tiles = _scan_tiles(bridge, radius=radius)
    return [t for t in tiles if t.kind == TileKind.WATER]


def _cluster_water_tiles(waters: list, max_gap: int = 2) -> list[list]:
    """Group water tiles into clusters.

    Two tiles belong to the same cluster if their Manhattan distance is
    ≤ ``max_gap``.  Uses single-linkage: a tile joins a cluster when it
    is close enough to *any* member.

    Returns a list of clusters (each cluster is a list of Tile objects),
    sorted by size descending.
    """
    if not waters:
        return []
    remaining = list(waters)
    clusters: list[list] = []
    while remaining:
        seed = remaining.pop(0)
        cluster = [seed]
        changed = True
        while changed:
            changed = False
            still_remaining = []
            for t in remaining:
                if any(abs(t.x - c.x) + abs(t.y - c.y) <= max_gap for c in cluster):
                    cluster.append(t)
                    changed = True
                else:
                    still_remaining.append(t)
            remaining = still_remaining
        clusters.append(cluster)
    clusters.sort(key=len, reverse=True)
    return clusters


def _shore_for_cluster(bridge, cluster: list) -> tuple | None:
    """Find the best reachable shore tile + facing direction for a water cluster.

    Tries water tiles from inside-out (closest to cluster centroid first).
    For each water tile, checks its 4 orthogonal neighbors for walkability.

    Returns ``(shore_x, shore_y, water_x, water_y, facing_int)`` or None.
    """
    if not cluster:
        return None
    cx = sum(t.x for t in cluster) / len(cluster)
    cy = sum(t.y for t in cluster) / len(cluster)
    # Sort by distance to centroid so we prefer interior water tiles (more
    # shore options) over edge tiles.
    ordered = sorted(cluster, key=lambda t: abs(t.x - cx) + abs(t.y - cy))
    water_coords = {(t.x, t.y) for t in cluster}
    for w in ordered:
        for dx, dy, facing in [(0, -1, 2), (0, 1, 0), (-1, 0, 1), (1, 0, 3)]:
            sx, sy = w.x + dx, w.y + dy
            if (sx, sy) in water_coords:
                continue  # shore tile is itself water — skip
            if _walk_adjacent_to(bridge, w.x, w.y):
                # Verify we actually ended up next to this water tile
                px, py, _, _ = _player_state(bridge)
                real_facing = _direction_to_neighbor(px, py, w.x, w.y)
                if real_facing is not None:
                    return (px, py, w.x, w.y, real_facing)
    return None


# ---------------------------------------------------------------------------
# scan_fishing_spots
# ---------------------------------------------------------------------------


@tool(
    name="scan_fishing_spots",
    description=(
        "★ 钓鱼侦察 ★ 扫描当前地图周围的水域，返回所有可用钓点。"
        "每个钓点包含：id、岸边坐标、水块数量、面朝方向、是否可达。"
        "用这个工具先看有哪些钓点，再用 fish_at_location(spot_id=N) 去指定钓点钓鱼。"
        "水块数量越多的钓点通常越好。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "radius": {
                "type": "integer",
                "minimum": 3,
                "maximum": 16,
                "description": "搜索半径（默认 10）",
            },
        },
    },
)
def scan_fishing_spots_handler(args: dict[str, Any]) -> ToolResult:
    radius = int(args.get("radius") or 10)
    bridge = get_bridge()

    waters = _find_water_tiles(bridge, radius=radius)
    if not waters:
        return ToolResult(
            ok=False,
            summary=f"周围 {radius} 格内找不到水",
            reason="no_water",
        )

    clusters = _cluster_water_tiles(waters)

    # Get current location + season for fish info
    obs = bridge.observe()
    player = obs.get("Player", {})
    location = player.get("Location", "")
    season = obs.get("Season", "")

    from ..data.fish import fish_for_location

    likely_fish = fish_for_location(location, season)
    fish_names = [f.name for f in likely_fish]

    px, py, _, _ = _player_state(bridge)

    spots: list[dict[str, Any]] = []
    dir_words = ("up", "right", "down", "left")
    for i, cluster in enumerate(clusters):
        cx = sum(t.x for t in cluster) / len(cluster)
        cy = sum(t.y for t in cluster) / len(cluster)
        dist = abs(cx - px) + abs(cy - py)

        # Try to find a reachable shore tile (without actually walking there
        # — just check if any neighbor of any water tile is non-water).
        # We report reachable=True optimistically if a non-water neighbor exists;
        # actual pathfinding happens in fish_at_location.
        water_coords = {(t.x, t.y) for t in cluster}
        shore_candidates = []
        for t in cluster:
            for dx, dy, facing in [(0, -1, 2), (0, 1, 0), (-1, 0, 1), (1, 0, 3)]:
                sx, sy = t.x + dx, t.y + dy
                if (sx, sy) not in water_coords:
                    shore_candidates.append(
                        {"shore": [sx, sy], "water": [t.x, t.y], "direction": dir_words[facing]}
                    )

        spot: dict[str, Any] = {
            "id": i,
            "water_tiles": len(cluster),
            "center": [round(cx, 1), round(cy, 1)],
            "distance": round(dist, 1),
            "reachable": len(shore_candidates) > 0,
        }
        if shore_candidates:
            # Pick the shore candidate closest to player
            best = min(shore_candidates, key=lambda s: abs(s["shore"][0] - px) + abs(s["shore"][1] - py))
            spot["shore_tile"] = best["shore"]
            spot["direction"] = best["direction"]
        spots.append(spot)

    summary = f"找到 {len(spots)} 个钓点（共 {len(waters)} 块水）"
    if fish_names:
        summary += f"，当季可能钓到：{', '.join(fish_names[:5])}"

    return ToolResult(
        ok=True,
        summary=summary,
        data={
            "spots": spots,
            "location": location,
            "season": season,
            "likely_fish": fish_names,
        },
    )


# ---------------------------------------------------------------------------
# fish_one_catch
# ---------------------------------------------------------------------------


@tool(
    name="fish_one_catch",
    description=(
        "★ 钓鱼 ★ 在指定方向上钓一次鱼。脚本：1) 装备钓竿 2) 转向那个方向 3) 抛竿 "
        "4) 等待鱼咬钩 5) 收线 6) 等小游戏结束 7) 对比背包看有没有新物品。"
        "**不保证成功**——失败 OK，关键看返回的 reason。可能的 reason："
        "'caught'（钓到了，看 fish_caught 字段）/ 'escaped'（小游戏失败鱼跑了）/ "
        "'no_bite'（一直没鱼咬钩）/ 'no_water'（前面不是水）/ 'no_rod'（背包没钓竿）。"
        "调用前确保你**面前那一格是水**，否则会返回 no_water。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "direction": {
                "type": "string",
                "description": "面向哪个方向钓（'up'/'down'/'left'/'right' 或 'north'/'south'/...）",
            },
        },
        "required": ["direction"],
    },
)
def fish_one_catch_handler(args: dict[str, Any]) -> ToolResult:
    direction = args.get("direction")
    if not direction:
        return ToolResult(ok=False, summary="缺少 direction 参数", reason="missing_arg")
    try:
        facing = parse_direction(direction)
    except ValueError as e:
        return ToolResult(ok=False, summary=str(e), reason="bad_direction")

    bridge = get_bridge()

    ok, rod_name = _equip_any_rod()
    if not ok:
        return ToolResult(ok=False, summary="背包里没有任何钓竿", reason="no_rod")

    # Check the tile in front actually is water before casting (avoid wasted cast).
    px, py, _, _ = _player_state(bridge)
    dx, dy = {0: (0, -1), 1: (1, 0), 2: (0, 1), 3: (-1, 0)}[facing]
    tx, ty = px + dx, py + dy
    info = bridge.get_tile_info(tx, ty)
    if info:
        front = classify_tile(info)
        if front.kind != TileKind.WATER:
            return ToolResult(
                ok=False,
                summary=f"前方 ({tx},{ty}) 不是水",
                reason="no_water",
                data={"front_tile": front.kind.value},
            )

    bridge.face(facing)

    # Delegate to the C# mod's full-auto fishing routine. The mod handles:
    #   * max-power cast
    #   * waiting for the bite "!" window
    #   * auto-hooking on nibble
    #   * force-winning the BobberBar minigame
    # We just receive the structured result.
    result = bridge.fish_auto()
    ok = bool(result.get("ok"))
    reason = result.get("reason") or "unknown"
    fish = result.get("fish_name") or None
    qty = int(result.get("quantity") or 0)
    rod_back = result.get("rod") or rod_name

    if ok and fish:
        return ToolResult(
            ok=True,
            summary=f"钓到 {fish} ×{qty}（用 {rod_back}）",
            data={"fish_caught": fish, "quantity": qty, "rod": rod_back, "reason": reason},
            reason="caught",
        )
    return ToolResult(
        ok=False,
        summary=f"这一杆没收获（{reason}）",
        reason=reason,
        data={"rod": rod_back, "raw": result},
    )


# ---------------------------------------------------------------------------
# fish_at_location
# ---------------------------------------------------------------------------


@tool(
    name="fish_at_location",
    description=(
        "★ 钓鱼 ★ 在当前地图找水边并连续钓 N 次。"
        "可以指定 spot_id（来自 scan_fishing_spots）或 target_tile 坐标去特定钓点；"
        "不指定则自动走到最近的水边。"
        "返回累计钓到的鱼列表 + 每次失败的 reason。"
        "**当前地图必须有水**（农场池塘 / 森林河 / 山湖 / 海滩），否则返回 no_water。"
        "建议先 `scan_fishing_spots()` 看有哪些钓点，再用 spot_id 指定。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "max_attempts": {
                "type": "integer",
                "minimum": 1,
                "maximum": 30,
                "description": "最多尝试钓几次（默认 3）",
            },
            "radius": {
                "type": "integer",
                "minimum": 3,
                "maximum": 16,
                "description": "搜索水域的半径（默认 8）",
            },
            "spot_id": {
                "type": "integer",
                "minimum": 0,
                "description": "scan_fishing_spots 返回的钓点 id，指定后走到该钓点钓鱼",
            },
            "target_tile": {
                "type": "array",
                "items": {"type": "integer"},
                "minItems": 2,
                "maxItems": 2,
                "description": "直接指定岸边坐标 [x, y]，走到该位置钓鱼",
            },
        },
    },
)
def fish_at_location_handler(args: dict[str, Any]) -> ToolResult:
    max_attempts = int(args.get("max_attempts") or 3)
    radius = int(args.get("radius") or 8)
    spot_id = args.get("spot_id")
    target_tile = args.get("target_tile")
    bridge = get_bridge()

    ok, _ = _equip_any_rod()
    if not ok:
        return ToolResult(ok=False, summary="背包里没有任何钓竿", reason="no_rod")

    waters = _find_water_tiles(bridge, radius=radius)
    if not waters:
        return ToolResult(
            ok=False,
            summary=f"周围 {radius} 格内找不到水",
            reason="no_water",
        )

    px, py, _, _ = _player_state(bridge)
    target = None

    if target_tile is not None:
        # Walk to the specified tile and find a water tile adjacent to it.
        tx, ty = int(target_tile[0]), int(target_tile[1])
        bridge.move_to_tile(tx, ty)
        px, py, _, _ = _player_state(bridge)
        # Find the closest water tile from the new position
        waters_refreshed = _find_water_tiles(bridge, radius=4)
        if waters_refreshed:
            waters_refreshed.sort(key=lambda t: abs(t.x - px) + abs(t.y - py))
            for w in waters_refreshed:
                if _walk_adjacent_to(bridge, w.x, w.y):
                    target = w
                    break
    elif spot_id is not None:
        # Use clustered spots to find the target water tile
        clusters = _cluster_water_tiles(waters)
        if spot_id < 0 or spot_id >= len(clusters):
            return ToolResult(
                ok=False,
                summary=f"spot_id={spot_id} 无效，共 {len(clusters)} 个钓点（0~{len(clusters)-1}）",
                reason="bad_spot_id",
            )
        cluster = clusters[spot_id]
        # Walk to any reachable water tile in this cluster
        cluster.sort(key=lambda t: abs(t.x - px) + abs(t.y - py))
        for w in cluster:
            if _walk_adjacent_to(bridge, w.x, w.y):
                target = w
                break
        if target is None:
            return ToolResult(
                ok=False,
                summary=f"钓点 #{spot_id}（{len(cluster)} 块水）周围走不过去",
                reason="unreachable_water",
            )
    else:
        # Default: walk to the closest reachable water tile
        waters.sort(key=lambda t: abs(t.x - px) + abs(t.y - py))
        for w in waters:
            if _walk_adjacent_to(bridge, w.x, w.y):
                target = w
                break

    if target is None:
        return ToolResult(
            ok=False,
            summary=f"找到 {len(waters)} 块水但都走不过去",
            reason="unreachable_water",
        )

    px, py, _, _ = _player_state(bridge)
    facing = _direction_to_neighbor(px, py, target.x, target.y)
    if facing is None:
        return ToolResult(ok=False, summary="水块不在相邻格", reason="unreachable_water")

    dir_word = ("up", "right", "down", "left")[facing]

    catches: list[dict[str, Any]] = []
    failures: list[str] = []
    for i in range(max_attempts):
        res = fish_one_catch_handler({"direction": dir_word})
        if res.ok and res.data and res.data.get("fish_caught"):
            catches.append({"name": res.data["fish_caught"], "quantity": res.data.get("quantity", 1)})
        else:
            failures.append(res.reason or "unknown")
            if res.reason in {"no_rod", "no_water", "bad_direction"}:
                break

    summary = f"钓鱼 {max_attempts} 次：成功 {len(catches)}"
    if catches:
        summary += "（" + ", ".join(f"{c['name']}×{c['quantity']}" for c in catches) + "）"
    if failures:
        summary += f"，失败 {len(failures)}（{', '.join(failures)}）"

    return ToolResult(
        ok=True,
        summary=summary,
        data={
            "catches": catches,
            "failures": failures,
            "attempts": max_attempts,
            "shore_tile": [px, py],
            "water_tile": [target.x, target.y],
        },
    )
