"""Fish knowledge base — water type → likely catches by season.

Tiny by design: just enough so the AI can pick *where* to go fishing
based on what it wants. Not a full bestiary; the game still decides
what actually bites.

Water types we recognize:
  * ``farm_pond`` — the pond on Farm
  * ``river``    — Town / Forest river tiles
  * ``lake``     — Mountain lake
  * ``ocean``    — Beach
  * ``forest_pond`` — the small pond in Cindersap Forest
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FishInfo:
    name: str
    seasons: tuple[str, ...]
    time: str            # human-readable, e.g. "all day", "6am-7pm"
    difficulty: str      # "easy" / "medium" / "hard"


# Subset — common, recognizable fish across the early game.
FISH_BY_WATER: dict[str, list[FishInfo]] = {
    "river": [
        FishInfo("Sunfish", ("spring", "summer"), "6am-7pm", "easy"),
        FishInfo("Catfish", ("spring", "fall"), "6am-12am (rain)", "hard"),
        FishInfo("Shad", ("spring", "summer", "fall"), "9am-2am", "medium"),
        FishInfo("Smallmouth Bass", ("spring", "fall"), "all day", "easy"),
    ],
    "lake": [
        FishInfo("Carp", ("spring", "summer", "fall", "winter"), "all day", "easy"),
        FishInfo("Largemouth Bass", ("all",), "6am-7pm", "medium"),
        FishInfo("Bullhead", ("all",), "all day", "easy"),
    ],
    "ocean": [
        FishInfo("Sardine", ("spring", "fall", "winter"), "6am-7pm", "easy"),
        FishInfo("Anchovy", ("spring", "fall"), "all day", "easy"),
        FishInfo("Tuna", ("summer", "winter"), "6am-7pm", "medium"),
        FishInfo("Halibut", ("spring", "summer", "winter"), "6am-11am, 7pm-2am", "medium"),
    ],
    "farm_pond": [
        FishInfo("Carp", ("spring", "summer", "fall", "winter"), "all day", "easy"),
    ],
    "forest_pond": [
        FishInfo("Carp", ("spring", "summer", "fall", "winter"), "all day", "easy"),
        FishInfo("Catfish", ("spring", "fall"), "6am-12am (rain)", "hard"),
        FishInfo("Walleye", ("fall", "winter"), "12pm-2am (rain)", "medium"),
    ],
}


# Map StarDojo location names → water type. AI passes a location name and
# we tell it what to expect.
LOCATION_TO_WATER: dict[str, str] = {
    "Farm": "farm_pond",
    "Town": "river",
    "Forest": "forest_pond",   # the main forest pond; Forest river also exists
    "Mountain": "lake",
    "Beach": "ocean",
}


def fish_for_location(location: str, season: str | None = None) -> list[FishInfo]:
    """Return likely catches at a given map (optionally filtered by season)."""
    water = LOCATION_TO_WATER.get(location)
    if water is None:
        return []
    fish = FISH_BY_WATER.get(water, [])
    if not season:
        return list(fish)
    s = season.strip().lower()
    return [f for f in fish if "all" in f.seasons or s in f.seasons]
