"""Tests for fishing tools.

We bypass real time.sleep via monkeypatch and drive the menu/inventory
state through observe_sequence.
"""

from __future__ import annotations

import stardew_anima.tools.fishing as fishing
from stardew_anima.tools.registry import registry
from tests.conftest import make_player, make_tile


def _no_sleep(monkeypatch):
    monkeypatch.setattr(fishing._t, "sleep", lambda *_: None)


def _inv_with_rod(extra=None):
    base = [
        {"Name": "Bamboo Pole", "Quantity": 1},
        {"Name": "Hoe", "Quantity": 1},
    ]
    if extra:
        base.extend(extra)
    return base


def test_fish_one_catch_no_rod(bridge, fake_proxy):
    fake_proxy.observe_returns = {
        "Player": make_player(inventory=[{"Name": "Hoe", "Quantity": 1}])
    }
    res = registry.call("fish_one_catch", {"direction": "down"})
    assert not res.ok
    assert res.reason == "no_rod"


def test_fish_one_catch_missing_direction(bridge, fake_proxy):
    fake_proxy.observe_returns = {"Player": make_player(inventory=_inv_with_rod())}
    res = registry.call("fish_one_catch", {})
    assert not res.ok
    assert res.reason == "missing_arg"


def test_fish_one_catch_no_water_in_front(bridge, fake_proxy):
    fake_proxy.observe_returns = {
        "Player": make_player(x=10, y=10, inventory=_inv_with_rod())
    }
    # Tile in front (south = 10,11) is grass, not water
    fake_proxy.surroundings_returns = [make_tile(10, 11)]
    res = registry.call("fish_one_catch", {"direction": "down"})
    assert not res.ok
    assert res.reason == "no_water"


def test_fish_one_catch_caught(bridge, fake_proxy, monkeypatch):
    """C# autopilot returns a successful catch."""
    _no_sleep(monkeypatch)
    fake_proxy.observe_returns = {
        "Player": make_player(x=10, y=10, inventory=_inv_with_rod())
    }
    fake_proxy.surroundings_returns = [
        make_tile(10, 11, terrain_at_tile="Water"),
    ]
    fake_proxy.fish_auto_result = {
        "ok": True,
        "reason": "caught",
        "fish_name": "Sunfish",
        "quantity": 1,
        "rod": "Bamboo Pole",
    }
    res = registry.call("fish_one_catch", {"direction": "down"})
    assert res.ok, res.summary
    assert res.reason == "caught"
    assert res.data["fish_caught"] == "Sunfish"


def test_fish_one_catch_no_catch(bridge, fake_proxy, monkeypatch):
    """C# autopilot reports no_catch."""
    _no_sleep(monkeypatch)
    fake_proxy.observe_returns = {
        "Player": make_player(x=10, y=10, inventory=_inv_with_rod())
    }
    fake_proxy.surroundings_returns = [
        make_tile(10, 11, terrain_at_tile="Water"),
    ]
    fake_proxy.fish_auto_result = {"ok": False, "reason": "no_catch", "rod": "Bamboo Pole"}
    res = registry.call("fish_one_catch", {"direction": "down"})
    assert not res.ok
    assert res.reason == "no_catch"


def test_fish_at_location_no_water(bridge, fake_proxy):
    fake_proxy.observe_returns = {
        "Player": make_player(x=10, y=10, inventory=_inv_with_rod())
    }
    fake_proxy.surroundings_returns = [make_tile(11, 10), make_tile(12, 10)]
    res = registry.call("fish_at_location", {"max_attempts": 2})
    assert not res.ok
    assert res.reason == "no_water"


def test_fish_at_location_walks_to_shore_and_loops(bridge, fake_proxy, monkeypatch):
    _no_sleep(monkeypatch)

    inv = _inv_with_rod()
    player = make_player(x=10, y=10, inventory=inv)
    fake_proxy.observe_returns = {"Player": player}
    # one water tile to the south
    fake_proxy.surroundings_returns = [
        make_tile(10, 12, terrain_at_tile="Water"),
    ]
    fake_proxy.post_message_returns = {"move%": "true", "move_relative%": "true"}

    res = registry.call("fish_at_location", {"max_attempts": 1, "radius": 5})
    # We don't assert success — fish_one_catch will likely report no_bite in
    # this lean fixture, but the high-level tool should still ok=True with
    # a structured failure list.
    assert res.ok
    assert res.data["water_tile"] == [10, 12]
    assert res.data["attempts"] == 1


def test_water_tile_classified():
    from stardew_anima.world import classify_tile, TileKind

    raw = {"position": [5, 5], "terrain_at_tile": "Water", "placeable": False}
    assert classify_tile(raw).kind == TileKind.WATER

    # tile_properties path
    raw2 = {"position": [5, 6], "tile_properties": "Water True", "placeable": False}
    assert classify_tile(raw2).kind == TileKind.WATER

    # watered hoedirt should NOT be misclassified as water
    raw3 = {"position": [5, 7], "terrain_at_tile": "HoeDirt water", "placeable": True}
    assert classify_tile(raw3).kind == TileKind.TILLED_WATERED


def test_scan_fishing_spots_no_water(bridge, fake_proxy):
    fake_proxy.observe_returns = {
        "Player": make_player(x=10, y=10, inventory=_inv_with_rod(), location="Farm"),
        "Season": "spring",
    }
    fake_proxy.surroundings_returns = [make_tile(11, 10), make_tile(12, 10)]
    res = registry.call("scan_fishing_spots", {"radius": 5})
    assert not res.ok
    assert res.reason == "no_water"


def test_scan_fishing_spots_finds_clusters(bridge, fake_proxy):
    fake_proxy.observe_returns = {
        "Player": make_player(x=10, y=10, inventory=_inv_with_rod(), location="Beach"),
        "Season": "spring",
    }
    # Two distinct water clusters: one at (12,10)-(13,10), another at (10,15)
    fake_proxy.surroundings_returns = [
        make_tile(12, 10, terrain_at_tile="Water"),
        make_tile(13, 10, terrain_at_tile="Water"),
        make_tile(10, 15, terrain_at_tile="Water"),
    ]
    res = registry.call("scan_fishing_spots", {"radius": 8})
    assert res.ok
    spots = res.data["spots"]
    assert len(spots) == 2
    # Cluster with 2 water tiles should be first (sorted by size desc)
    assert spots[0]["water_tiles"] == 2
    assert spots[1]["water_tiles"] == 1
    assert res.data["location"] == "Beach"
    assert res.data["season"] == "spring"
    assert "Sardine" in res.data["likely_fish"]


def test_scan_fishing_spots_single_cluster(bridge, fake_proxy):
    fake_proxy.observe_returns = {
        "Player": make_player(x=10, y=10, inventory=_inv_with_rod(), location="Mountain"),
        "Season": "summer",
    }
    # Adjacent water tiles form one cluster
    fake_proxy.surroundings_returns = [
        make_tile(12, 10, terrain_at_tile="Water"),
        make_tile(12, 11, terrain_at_tile="Water"),
        make_tile(13, 10, terrain_at_tile="Water"),
    ]
    res = registry.call("scan_fishing_spots", {"radius": 8})
    assert res.ok
    spots = res.data["spots"]
    assert len(spots) == 1
    assert spots[0]["water_tiles"] == 3
    assert spots[0]["id"] == 0


def test_fish_at_location_with_spot_id(bridge, fake_proxy, monkeypatch):
    _no_sleep(monkeypatch)

    inv = _inv_with_rod()
    player = make_player(x=10, y=10, inventory=inv)
    fake_proxy.observe_returns = {"Player": player}
    # Two clusters: cluster 0 (bigger) at (14,10)-(15,10), cluster 1 at (10,12)
    fake_proxy.surroundings_returns = [
        make_tile(14, 10, terrain_at_tile="Water"),
        make_tile(15, 10, terrain_at_tile="Water"),
        make_tile(10, 12, terrain_at_tile="Water"),
    ]
    fake_proxy.post_message_returns = {"move%": "true", "move_relative%": "true"}

    # Ask for spot_id=1 (the smaller cluster at 10,12)
    res = registry.call("fish_at_location", {"max_attempts": 1, "spot_id": 1})
    assert res.ok
    assert res.data["water_tile"] == [10, 12]


def test_fish_at_location_bad_spot_id(bridge, fake_proxy):
    fake_proxy.observe_returns = {
        "Player": make_player(x=10, y=10, inventory=_inv_with_rod())
    }
    fake_proxy.surroundings_returns = [
        make_tile(10, 12, terrain_at_tile="Water"),
    ]
    res = registry.call("fish_at_location", {"spot_id": 5})
    assert not res.ok
    assert res.reason == "bad_spot_id"


def test_fish_at_location_with_target_tile(bridge, fake_proxy, monkeypatch):
    _no_sleep(monkeypatch)

    inv = _inv_with_rod()
    player = make_player(x=10, y=10, inventory=inv)
    fake_proxy.observe_returns = {"Player": player}
    fake_proxy.surroundings_returns = [
        make_tile(10, 12, terrain_at_tile="Water"),
    ]
    fake_proxy.post_message_returns = {"move%": "true", "move_relative%": "true"}

    res = registry.call("fish_at_location", {"max_attempts": 1, "target_tile": [10, 11]})
    assert res.ok
    assert res.data["water_tile"] == [10, 12]


def test_cluster_water_tiles():
    """Unit test for the clustering algorithm."""
    from stardew_anima.tools.fishing import _cluster_water_tiles
    from stardew_anima.world.tiles import Tile, TileKind

    def w(x, y):
        return Tile(x, y, TileKind.WATER, {})

    # Two clusters: (0,0)-(1,0)-(2,0) and (10,10)
    tiles = [w(0, 0), w(1, 0), w(2, 0), w(10, 10)]
    clusters = _cluster_water_tiles(tiles, max_gap=2)
    assert len(clusters) == 2
    assert len(clusters[0]) == 3  # bigger cluster first
    assert len(clusters[1]) == 1

    # Single tile
    clusters = _cluster_water_tiles([w(5, 5)])
    assert len(clusters) == 1

    # Empty
    clusters = _cluster_water_tiles([])
    assert len(clusters) == 0


def test_registry_has_fishing_tools():
    names = {t.name for t in registry.all()}
    assert {"fish_one_catch", "fish_at_location", "scan_fishing_spots"}.issubset(names)
