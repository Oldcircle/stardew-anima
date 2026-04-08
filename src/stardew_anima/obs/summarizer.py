"""Translate StarDojo's observe JSON into LLM-friendly text.

LLMs reason much better on terse natural-language summaries than on raw JSON.
This module is the only place that knows the layout of StarDojo's observation
schema (see ``vendor/stardojo/env/observation.py``). Tools call ``summarize``
and pass the resulting string to LLM-facing fields.

The schema uses CaseInsensitiveDict on the StarDojo side, so we treat keys
case-insensitively here too.
"""

from __future__ import annotations

from typing import Any

SEASON_CN = {"spring": "春", "summer": "夏", "fall": "秋", "winter": "冬"}


def _ci_get(d: dict | None, key: str, default: Any = None) -> Any:
    if not d:
        return default
    if key in d:
        return d[key]
    lk = key.lower()
    for k, v in d.items():
        if str(k).lower() == lk:
            return v
    return default


def _format_time(t: Any) -> str:
    """StarDojo time is e.g. 930 → 09:30, 1830 → 18:30."""
    if t is None:
        return "??:??"
    try:
        if isinstance(t, (list, tuple)):
            t = t[0]
        n = int(float(t))
        return f"{n // 100:02d}:{n % 100:02d}"
    except (ValueError, TypeError):
        return str(t)


def _format_inventory(inv: Any) -> str:
    """Render inventory as ``Name×qty`` chunks. Tolerates both string-only
    payloads (older schema) and the real-schema list of ``{Name, Quantity}``
    dicts. Empty slots (Name=None) are dropped."""
    if not inv:
        return "（空）"
    if not isinstance(inv, list):
        return str(inv)

    parts: list[str] = []
    for item in inv:
        if isinstance(item, dict):
            name = _ci_get(item, "Name")
            qty = _ci_get(item, "Quantity") or 0
            if not name:
                continue
            parts.append(f"{name}×{qty}" if qty and qty != 1 else str(name))
        elif item:
            parts.append(str(item))
    return ", ".join(parts) if parts else "（空）"


_FACING_CN = {0: "↑北", 1: "→东", 2: "↓南", 3: "←西"}


def summarize_observation(obs: dict[str, Any] | None) -> str:
    """Render an observe-v2 dict as a multi-line text block."""
    if not obs:
        return "[无观察数据 — 检查游戏是否在运行]"

    player = _ci_get(obs, "Player", {}) or {}
    state = _ci_get(obs, "GameState", {}) or {}
    farm = _ci_get(obs, "Farm", {}) or {}
    menu = _ci_get(obs, "CurrentMenuData", {}) or {}

    season = SEASON_CN.get(str(_ci_get(state, "Season", "")).lower(), _ci_get(state, "Season", "?"))
    day = _ci_get(state, "DayOfMonth", "?")
    # Real schema uses "Time"; older schema uses "TimeOfDay".
    time_raw = _ci_get(state, "Time")
    if time_raw is None:
        time_raw = _ci_get(state, "TimeOfDay")
    time_str = _format_time(time_raw)
    weather = _ci_get(state, "Weather", "?")
    location = _ci_get(player, "Location", "?")

    pos = _ci_get(player, "Position") or {}
    px = _ci_get(pos, "X")
    py = _ci_get(pos, "Y")
    pos_str = f" ({int(px)},{int(py)})" if isinstance(px, (int, float)) and isinstance(py, (int, float)) else ""

    facing = _ci_get(player, "FacingDirection")
    facing_str = f" 朝{_FACING_CN.get(facing, '?')}" if facing is not None else ""

    health = _ci_get(player, "Health", "?")
    stamina = _ci_get(player, "Stamina", "?")
    if isinstance(stamina, float):
        stamina = int(stamina)
    money = _ci_get(player, "Money", "?")
    inv = _format_inventory(_ci_get(player, "Inventory"))

    lines: list[str] = [
        f"[{location}{pos_str}{facing_str} · {season} {day}日 · {time_str} · {weather}]",
        f"HP {health} · 体力 {stamina} · 钱 ¥{money}",
        f"背包：{inv}",
    ]

    # Real schema: top-level Crops; older: nested under Farm.Crops.
    crops = _ci_get(obs, "Crops") or _ci_get(farm, "Crops")
    if crops:
        lines.append(f"作物：{len(crops)} 株")

    exits = _ci_get(obs, "Exits")
    if exits and isinstance(exits, list):
        names = []
        for e in exits[:6]:
            if isinstance(e, dict):
                target = _ci_get(e, "target") or _ci_get(e, "TargetLocation") or _ci_get(e, "Name")
                if target:
                    names.append(str(target))
        if names:
            lines.append(f"出口可去：{', '.join(names)}")

    npcs = _ci_get(obs, "NPCs")
    if npcs:
        # Filter to NPCs in the same location as the player.
        same_loc = [
            n for n in npcs
            if isinstance(n, dict) and str(_ci_get(n, "Location", "")) == str(location)
        ]
        if same_loc:
            names = [str(_ci_get(n, "Name", "?")) for n in same_loc[:8]]
            lines.append(f"同地点 NPC：{', '.join(names)}")

    menu_type = _ci_get(menu, "MenuType")
    if menu_type:
        details = _ci_get(menu, "Details", "")
        lines.append(f"当前菜单：{menu_type}" + (f" — {details}" if details else ""))

    return "\n".join(lines)
