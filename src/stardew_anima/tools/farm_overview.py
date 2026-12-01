"""Whole-map observation tools for the valley and island farms."""

from collections import Counter
from typing import Any

from ..bridge.farm_snapshot import SnapshotError, read_farm_snapshot
from .registry import ToolResult, tool


_SECTIONS = ("soil", "objects", "terrain", "buildings", "animals")
_PARAMETERS = {
    "type": "object",
    "properties": {
        "details": {"type": "string", "enum": list(_SECTIONS), "description": "按类别分页返回坐标明细"},
        "offset": {"type": "integer", "minimum": 0, "default": 0},
        "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 50},
    },
}


@tool(name="get_farm_overview", parameters=_PARAMETERS,
      description="读取主农场整张室外地图的只读快照。默认返回农事汇总，可分页查询坐标。")
def get_farm_overview(args: dict[str, Any]) -> ToolResult:
    return _overview("Farm", "主农场", args)


@tool(name="get_island_farm_overview", parameters=_PARAMETERS,
      description="读取姜岛西部农场的只读快照，无需角色在岛上。可分页查坐标，未解锁时返回原因。")
def get_island_farm_overview(args: dict[str, Any]) -> ToolResult:
    return _overview("IslandWest", "姜岛农场", args)


def _overview(location: str, label: str, args: dict[str, Any]) -> ToolResult:
    section = args.get("details")
    offset = args.get("offset", 0)
    limit = args.get("limit", 50)
    if (section is not None and section not in _SECTIONS
            or type(offset) is not int or offset < 0
            or type(limit) is not int or not 1 <= limit <= 100):
        return ToolResult(False, "明细类别、offset 或 limit 无效", reason="bad_argument")

    try:
        snapshot = read_farm_snapshot()
    except SnapshotError as exc:
        return ToolResult(False, str(exc), reason=exc.reason)

    data = {"location": location, "captured_at": snapshot["captured_at"]}
    if snapshot.get("status") == "save_not_loaded":
        return ToolResult(False, "尚未加载游戏存档", data=data, reason="save_not_loaded")
    if snapshot.get("status") != "ok":
        return ToolResult(False, "农场快照未就绪", data=data, reason="snapshot_invalid")

    farms = snapshot.get("farms")
    farm = farms.get(location) if isinstance(farms, dict) else None
    if isinstance(farm, dict) and farm.get("status") == "island_locked":
        return ToolResult(False, "姜岛西部农场尚未解锁", data=data, reason="island_locked")
    if not isinstance(farm, dict) or farm.get("status") != "ok":
        return ToolResult(False, f"当前无法读取{label}地图", data=data, reason="location_unavailable")

    sections = {key: farm.get(key) for key in _SECTIONS}
    if any(not isinstance(items, list) or any(not isinstance(item, dict) for item in items)
           for items in sections.values()):
        return ToolResult(False, "农场明细格式无效", data=data, reason="snapshot_invalid")

    crop_counts: dict[str, dict[str, Any]] = {}
    ready = needs_water = empty = 0
    for tile in sections["soil"]:
        crop = tile.get("crop")
        if crop is None:
            empty += not tile.get("blocked", False)
            continue
        if (not isinstance(crop, dict) or not isinstance(crop.get("id"), str)
                or crop.get("status") not in ("ready", "growing", "dead")):
            return ToolResult(False, "作物明细格式无效", data=data, reason="snapshot_invalid")
        status = crop["status"]
        counts = crop_counts.setdefault(crop["id"], {
            "name": crop.get("name", crop["id"]), "ready": 0, "growing": 0, "dead": 0,
        })
        counts[status] += 1
        ready += status == "ready"
        needs_water += status == "growing" and not tile.get("watered", False)

    data.update(
        date=snapshot.get("date"), weather=farm.get("weather"),
        ignores_seasons=farm.get("ignores_seasons"), map_size=farm.get("map_size"),
        farmhouse_restored=farm.get("farmhouse_restored"),
        ready_to_harvest=ready, needs_water=needs_water, empty_tilled=empty,
        crops=crop_counts, counts={key: len(items) for key, items in sections.items()},
        object_counts=dict(Counter(str(item.get("kind", "other")) for item in sections["objects"])),
        terrain_counts=dict(Counter(str(item.get("kind", "other")) for item in sections["terrain"])),
    )
    if section is not None:
        items = sections[section]
        end = offset + limit
        data["details"] = {
            "section": section, "offset": offset, "total": len(items),
            "items": items[offset:end], "next_offset": end if end < len(items) else None,
        }
    summary = f"{label}全图：{ready} 格待收，{needs_water} 格待浇，{empty} 格已开垦空地"
    return ToolResult(True, summary, data=data)
