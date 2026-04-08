"""Farm state aggregation — the AI's farming dashboard.

Given a list of classified Tiles, count by kind so the AI can ask
"how many tiles need watering?" without scanning JSON itself.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from .tiles import Tile, TileKind


@dataclass
class FarmState:
    location: str
    scanned_radius: int
    tilled_dry: int = 0
    tilled_watered: int = 0
    crops_growing: int = 0
    crops_mature: int = 0
    debris_weeds: int = 0
    debris_twigs: int = 0
    debris_stones: int = 0
    debris_trees: int = 0
    empty_tillable: int = 0
    obstacles: int = 0
    samples: list[Tile] = field(default_factory=list)

    @property
    def total_debris(self) -> int:
        return self.debris_weeds + self.debris_twigs + self.debris_stones + self.debris_trees

    @property
    def needs_water_count(self) -> int:
        return self.tilled_dry + self.crops_growing


def scan_farm_state(location: str, scanned_radius: int, tiles: Iterable[Tile]) -> FarmState:
    state = FarmState(location=location, scanned_radius=scanned_radius)
    for t in tiles:
        if t.kind == TileKind.TILLED_DRY:
            state.tilled_dry += 1
        elif t.kind == TileKind.TILLED_WATERED:
            state.tilled_watered += 1
        elif t.kind == TileKind.CROP_GROWING:
            state.crops_growing += 1
        elif t.kind == TileKind.CROP_MATURE:
            state.crops_mature += 1
        elif t.kind == TileKind.DEBRIS_WEED:
            state.debris_weeds += 1
        elif t.kind == TileKind.DEBRIS_TWIG:
            state.debris_twigs += 1
        elif t.kind == TileKind.DEBRIS_STONE:
            state.debris_stones += 1
        elif t.kind == TileKind.DEBRIS_TREE:
            state.debris_trees += 1
        elif t.kind == TileKind.EMPTY:
            state.empty_tillable += 1
        elif t.kind == TileKind.OBSTACLE:
            state.obstacles += 1
        state.samples.append(t)
    return state


def summarize_farm_state(state: FarmState) -> str:
    """Render a FarmState as a brief, LLM-friendly text block."""
    lines = [f"[{state.location} 农场状态 · 扫描半径 {state.scanned_radius}]"]
    lines.append(
        f"  已开垦：{state.tilled_dry + state.tilled_watered + state.crops_growing + state.crops_mature} 格 "
        f"（已浇水 {state.tilled_watered + state.crops_growing}, 待浇水 {state.tilled_dry}）"
    )
    if state.crops_growing or state.crops_mature:
        lines.append(f"  作物：{state.crops_growing} 株生长中，{state.crops_mature} 株成熟可收")
    if state.empty_tillable:
        lines.append(f"  空地可开垦：{state.empty_tillable} 格")
    if state.total_debris:
        bits = []
        if state.debris_weeds: bits.append(f"{state.debris_weeds} 杂草")
        if state.debris_twigs: bits.append(f"{state.debris_twigs} 树枝")
        if state.debris_stones: bits.append(f"{state.debris_stones} 石头")
        if state.debris_trees: bits.append(f"{state.debris_trees} 树")
        lines.append(f"  待清理：{', '.join(bits)}")
    if state.obstacles:
        lines.append(f"  障碍物（不可通行）：{state.obstacles} 格")
    return "\n".join(lines)
