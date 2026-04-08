"""Hand-rolled adjacency graph of Stardew Valley locations.

Two kinds of map transitions exist in Stardew:

  1. **Outdoor warps**: tile-edge warps in ``currentLocation.warps`` that
     StarDojo's ``navigate%X`` command can follow directly. These connect
     outdoor maps (Farm ↔ BusStop ↔ Town, etc).

  2. **Door interactions**: building doors are NOT in the warps list. To
     enter a shop or house, the player must walk to a specific tile in the
     parent outdoor map and *interact* (not just step) with the door.

We model both: ``ADJACENCY`` is the warp graph (used by BFS), and
``DOOR_ENTRIES`` maps building names to {parent_map, stand_x, stand_y,
door_dir}. Building entries collected by trial-and-error in live testing.
"""

from __future__ import annotations

from collections import deque

# Undirected adjacency: each entry lists the maps you can directly navigate to
# via a warp from that location.
# Adjacency graph — directed edges representing what StarDojo's navigate%X can
# follow. Outdoor maps are bidirectional. Building interiors have a one-way
# OUTBOUND edge (the building's "exit" warp back to its parent), because the
# inbound direction needs an interact (handled separately via DOOR_ENTRIES).
ADJACENCY: dict[str, set[str]] = {
    # outdoor maps
    "Farm": {"FarmHouse", "FarmCave", "BusStop", "Forest", "Backwoods"},
    "FarmHouse": {"Farm", "Cellar"},
    "FarmCave": {"Farm"},
    "Cellar": {"FarmHouse"},
    "BusStop": {"Farm", "Town", "Backwoods"},
    "Backwoods": {"Farm", "BusStop", "Mountain"},
    "Town": {"BusStop", "Beach", "Forest"},
    "Forest": {"Farm", "Town"},
    "Mountain": {"Backwoods"},
    "Beach": {"Town"},
    # building interiors — outbound only; inbound is via DOOR_ENTRIES below
    "SeedShop": {"Town"},
    "Saloon": {"Town"},
    "Blacksmith": {"Town"},
    "JoshHouse": {"Town"},
    "HaleyHouse": {"Town"},
    "SamHouse": {"Town"},
    "Trailer": {"Town"},
    "ManorHouse": {"Town"},
    "ArchaeologyHouse": {"Town"},
    "Hospital": {"Town"},
    "CommunityCenter": {"Town"},
    "JojaMart": {"Town"},
    "ScienceHouse": {"Mountain"},
    "AnimalShop": {"Forest"},
    "WizardHouse": {"Forest"},
    "LeahHouse": {"Forest"},
    "ElliottHouse": {"Beach"},
    "FishShop": {"Beach"},
    "Tent": {"Mountain"},
    "AdventureGuild": {"Mountain"},
    "Mine": {"Mountain"},
    "Quarry": {"Mountain"},
    "Railroad": {"Mountain"},
}


# Door entries — buildings reached by walking to a tile in the parent map
# and interacting with the door. ``stand_x``/``stand_y`` is where the player
# must be standing; ``door_dir`` is the direction they face to interact.
DOOR_ENTRIES: dict[str, dict] = {
    # Verified in live testing 2026-04-08
    "SeedShop": {"parent": "Town", "stand_x": 44, "stand_y": 57, "door_dir": "north"},
    "FarmHouse": {"parent": "Farm", "stand_x": 64, "stand_y": 15, "door_dir": "north"},
    # add more buildings as we verify them
}


def neighbors(location: str) -> set[str]:
    return ADJACENCY.get(location, set())


def shortest_path(start: str, goal: str) -> list[str] | None:
    """BFS for the shortest hop sequence from ``start`` to ``goal``.

    Returns the full path including endpoints (e.g. ``['Farm', 'BusStop', 'Town']``)
    or None if unreachable.
    """
    if start == goal:
        return [start]
    if start not in ADJACENCY or goal not in ADJACENCY:
        return None

    visited = {start}
    queue: deque[tuple[str, list[str]]] = deque([(start, [start])])
    while queue:
        node, path = queue.popleft()
        for nb in neighbors(node):
            if nb in visited:
                continue
            new_path = path + [nb]
            if nb == goal:
                return new_path
            visited.add(nb)
            queue.append((nb, new_path))
    return None
