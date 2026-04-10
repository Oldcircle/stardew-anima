"""Tile classification — turn raw SurroundingsData entries into semantic kinds.

The high-level farming tools (till_area, water_all, plant_seeds, harvest_all)
all need to ask the same questions:

  * Is this tile passable empty grass I could till?
  * Is this tile already tilled but unwatered?
  * Is this tile a mature crop I could harvest?
  * Is there debris (weed/twig/stone/tree) blocking me?

Rather than each tool re-parsing the cryptic StarDojo schema, we centralize
classification here. The classification is **substring-based and lenient**:
StarDojo's strings vary across game versions, so we match on common substrings
and fall back to UNKNOWN.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Iterable


class TileKind(str, Enum):
    EMPTY = "empty"               # walkable, no debris, not tilled — could be tilled
    TILLED_DRY = "tilled_dry"     # HoeDirt, no water, no crop — could be planted or watered
    TILLED_WATERED = "tilled_watered"  # HoeDirt, watered, no crop
    CROP_GROWING = "crop_growing"
    CROP_MATURE = "crop_mature"
    DEBRIS_WEED = "debris_weed"
    DEBRIS_TWIG = "debris_twig"
    DEBRIS_STONE = "debris_stone"
    DEBRIS_TREE = "debris_tree"
    WATER = "water"               # fishable water tile (river/lake/ocean/pond)
    OBSTACLE = "obstacle"         # impassable structural (wall, building)
    UNKNOWN = "unknown"


@dataclass
class Tile:
    x: int
    y: int
    kind: TileKind
    raw: dict[str, Any]

    @property
    def is_tillable(self) -> bool:
        """Could this tile become tilled if we cleared debris first?"""
        return self.kind in {
            TileKind.EMPTY,
            TileKind.DEBRIS_WEED,
            TileKind.DEBRIS_TWIG,
            TileKind.DEBRIS_STONE,
        }

    @property
    def has_debris(self) -> bool:
        return self.kind in {
            TileKind.DEBRIS_WEED,
            TileKind.DEBRIS_TWIG,
            TileKind.DEBRIS_STONE,
            TileKind.DEBRIS_TREE,
        }

    @property
    def needs_water(self) -> bool:
        return self.kind == TileKind.TILLED_DRY or self.kind == TileKind.CROP_GROWING

    @property
    def is_mature_crop(self) -> bool:
        return self.kind == TileKind.CROP_MATURE


def parse_position(raw: dict[str, Any]) -> tuple[int, int] | None:
    p = raw.get("position")
    if isinstance(p, list) and len(p) >= 2:
        try:
            return int(p[0]), int(p[1])
        except (TypeError, ValueError):
            return None
    if isinstance(p, dict):
        try:
            return int(p.get("X", p.get("x"))), int(p.get("Y", p.get("y")))
        except (TypeError, ValueError):
            return None
    return None


def _s(v: Any) -> str:
    """Coerce a tile field to lowercase string for matching."""
    if v is None:
        return ""
    return str(v).strip().lower()


def classify_tile(raw: dict[str, Any]) -> Tile:
    """Inspect one tile dict and pick the most specific kind we can prove."""
    pos = parse_position(raw)
    if pos is None:
        return Tile(0, 0, TileKind.UNKNOWN, raw)

    terrain = _s(raw.get("terrain_at_tile"))
    crop = raw.get("crop_at_tile")
    debris = _s(raw.get("debris_at_tile"))
    obj = _s(raw.get("object_at_tile"))
    placeable = bool(raw.get("placeable", False))

    # crops first — most specific
    if crop:
        # crop_at_tile may be a dict with growth info, or a string
        if isinstance(crop, dict):
            stage = crop.get("growthStage", crop.get("GrowthStage"))
            phase_count = crop.get("phaseDays", crop.get("PhaseDays"))
            mature_flag = crop.get("fullyGrown") or crop.get("FullyGrown") or crop.get("isReady")
            if mature_flag:
                return Tile(*pos, TileKind.CROP_MATURE, raw)
            if isinstance(phase_count, list) and isinstance(stage, int):
                if stage >= len(phase_count):
                    return Tile(*pos, TileKind.CROP_MATURE, raw)
            return Tile(*pos, TileKind.CROP_GROWING, raw)
        # string fallback
        cs = _s(crop)
        if "ready" in cs or "mature" in cs or "harvest" in cs:
            return Tile(*pos, TileKind.CROP_MATURE, raw)
        return Tile(*pos, TileKind.CROP_GROWING, raw)

    # debris — StarDojo puts most in object_at_tile, but trees are a
    # TerrainFeature so they live in terrain_at_tile. Match all three fields.
    debris_text = f"{debris} {obj} {terrain}".strip()
    if "weed" in debris_text:
        return Tile(*pos, TileKind.DEBRIS_WEED, raw)
    if "twig" in debris_text or "stick" in debris_text or "branch" in debris_text:
        return Tile(*pos, TileKind.DEBRIS_TWIG, raw)
    if "stone" in debris_text or "rock" in debris_text or "boulder" in debris_text:
        return Tile(*pos, TileKind.DEBRIS_STONE, raw)
    if "tree" in debris_text or "stump" in debris_text or "log" in debris_text:
        return Tile(*pos, TileKind.DEBRIS_TREE, raw)

    # tilled dirt
    if "hoedirt" in terrain or "tilled" in terrain or "dirt" in terrain:
        if "water" in terrain or raw.get("isWatered") or raw.get("IsWatered"):
            return Tile(*pos, TileKind.TILLED_WATERED, raw)
        return Tile(*pos, TileKind.TILLED_DRY, raw)

    # water — fishable. The StardojoMod patch exposes ``is_water`` directly
    # via Game1.currentLocation.isWaterTile, which is the only reliable signal.
    # Fall back to string heuristics for older mod builds / unit-test fixtures.
    if raw.get("is_water"):
        return Tile(*pos, TileKind.WATER, raw)

    # water — fishable. Stardew exposes water either via tile_properties
    # ("Water" on the Back layer) or as a "water" terrain string. We must
    # check this *before* the obstacle fallback so fishing tools can find
    # shore tiles to face.
    tile_props = _s(raw.get("tile_properties"))
    back = _s(raw.get("back_at_tile"))
    water_text = f"{terrain} {tile_props} {back}"
    if "water" in water_text and "dirt" not in water_text and "hoedirt" not in water_text:
        return Tile(*pos, TileKind.WATER, raw)

    # obstacles
    if obj or not placeable:
        return Tile(*pos, TileKind.OBSTACLE, raw)

    return Tile(*pos, TileKind.EMPTY, raw)


def tiles_in_facing_rect(
    player_x: int,
    player_y: int,
    facing: int,
    width: int,
    height: int,
) -> list[tuple[int, int]]:
    """Compute the rectangle of tiles 'in front of' the player.

    The rectangle starts one tile in front of the player (in the facing
    direction) and extends ``height`` tiles forward and ``width`` tiles wide,
    centered laterally on the player. Returns row-major (x, y) pairs.

    Facing convention (StarDojo): 0=N 1=E 2=S 3=W.

    Examples (player at (10,10), width=3, height=2):
      facing south → rows y=11..12, x in 9..11
      facing north → rows y=8..9,   x in 9..11
      facing east  → cols x=11..12, y in 9..11
      facing west  → cols x=8..9,   y in 9..11
    """
    if width <= 0 or height <= 0:
        return []
    half = (width - 1) // 2
    out: list[tuple[int, int]] = []
    if facing == 0:  # north → -y
        for dy in range(1, height + 1):
            for dx in range(-half, -half + width):
                out.append((player_x + dx, player_y - dy))
    elif facing == 2:  # south → +y
        for dy in range(1, height + 1):
            for dx in range(-half, -half + width):
                out.append((player_x + dx, player_y + dy))
    elif facing == 1:  # east → +x
        for dx in range(1, height + 1):
            for dy in range(-half, -half + width):
                out.append((player_x + dx, player_y + dy))
    elif facing == 3:  # west → -x
        for dx in range(1, height + 1):
            for dy in range(-half, -half + width):
                out.append((player_x - dx, player_y + dy))
    return out


def filter_tiles_in_rect(
    surroundings: Iterable[Tile],
    rect: Iterable[tuple[int, int]],
) -> list[Tile]:
    """Pick tiles from a surroundings list whose (x,y) is in ``rect``."""
    want = set(rect)
    return [t for t in surroundings if (t.x, t.y) in want]
