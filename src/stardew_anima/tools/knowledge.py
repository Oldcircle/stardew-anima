"""Knowledge tools — offline lookup of crops / NPCs / recipes.

These are pure data queries; they never touch the bridge. Their job is to
keep the AI from hallucinating game facts ("parsnips take 7 days" — actually 4).
"""

from __future__ import annotations

from typing import Any

from ..data import get_crop, get_npc, list_crops_for_season
from .registry import ToolResult, tool


def _format_crop(c: dict) -> str:
    seasons = "/".join(c["seasons"])
    regrow = "（多次收获）" if c["regrows"] else ""
    return (
        f"{c['name']}{regrow}：{seasons}季 · 生长 {c['growth_days']} 天 · "
        f"售价 {c['sell_price']}g · 种子 {c['buy_price']}g（{c['seed_name']}）"
    )


@tool(
    name="lookup_seasonal_crops",
    description=(
        "★ 知识 ★ 列出某个季节能种的所有作物（生长天数/售价/种子价/是否多次收获）。"
        "用来决定开春种什么、夏季换什么。season 不传 = 用游戏当前季节。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "season": {"type": "string", "enum": ["spring", "summer", "fall", "winter"]}
        },
    },
)
def lookup_seasonal_crops_handler(args: dict[str, Any]) -> ToolResult:
    season = args.get("season")
    if not season:
        # try observe
        from .registry import get_bridge

        bridge = get_bridge()
        try:
            raw = bridge.observe()
            season = raw.get("GameState", {}).get("Season", "spring")
        except Exception:
            season = "spring"

    crops = list_crops_for_season(season)
    if not crops:
        return ToolResult(ok=True, summary=f"{season} 季没有可种作物", data={"crops": []})

    lines = [f"[{season} 季可种作物 · {len(crops)} 种]"]
    for c in crops:
        lines.append("  " + _format_crop(c))

    return ToolResult(
        ok=True,
        summary="\n".join(lines),
        data={"season": season, "crops": crops},
    )


@tool(
    name="lookup_crop",
    description="★ 知识 ★ 查单一作物的生长信息（按作物名或种子名）。",
    parameters={
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"],
    },
)
def lookup_crop_handler(args: dict[str, Any]) -> ToolResult:
    name = args.get("name", "")
    c = get_crop(name)
    if c is None:
        return ToolResult(ok=False, summary=f"未知作物 {name}", reason="not_found")
    return ToolResult(ok=True, summary=_format_crop(c), data=c)


@tool(
    name="lookup_npc",
    description=(
        "★ 知识 ★ 查 NPC 的喜爱礼物 / 生日 / 大致活动地点。"
        "送礼前先查一下能避免送错变成扣好感。"
    ),
    parameters={
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"],
    },
)
def lookup_npc_handler(args: dict[str, Any]) -> ToolResult:
    name = args.get("name", "")
    npc = get_npc(name)
    if npc is None:
        return ToolResult(ok=False, summary=f"知识库里没有 {name}", reason="not_found")

    lines = [f"[{npc['name']} · 生日 {npc['birthday']}]"]
    lines.append(f"  常在：{npc['typical_location']}")
    lines.append(f"  喜爱：{', '.join(npc['loves'])}")
    if npc.get("hates"):
        lines.append(f"  讨厌：{', '.join(npc['hates'])}")
    if npc.get("marriageable"):
        lines.append("  ❤️ 可结婚对象")

    return ToolResult(ok=True, summary="\n".join(lines), data=npc)
