"""Tests for chop_trees_nearby / clear_weeds_nearby / mine_stones_nearby."""

from stardew_anima.tools.registry import registry
from tests.conftest import make_player, make_tile


def _player_obs(**kw) -> dict:
    return {"Player": make_player(**kw)}


def test_clear_weeds_nearby_basic(bridge, fake_proxy):
    fake_proxy.observe_returns = _player_obs(x=10, y=10)
    fake_proxy.surroundings_returns = [
        make_tile(11, 10, object_at_tile="Weeds"),
        make_tile(12, 10, object_at_tile="Weeds"),
        make_tile(10, 11, object_at_tile="Weeds"),
    ]
    fake_proxy.post_message_returns = {"move%": "true", "move_relative%": "true"}
    res = registry.call("clear_weeds_nearby", {"radius": 5, "max_count": 10})
    assert res.ok
    assert res.data["found"] == 3
    assert res.data["cleared"] == 3


def test_clear_weeds_no_scythe(bridge, fake_proxy):
    fake_proxy.observe_returns = _player_obs(inventory=[{"Name": "Hoe", "Quantity": 1}])
    res = registry.call("clear_weeds_nearby")
    assert not res.ok
    assert res.reason == "no_scythe"


def test_clear_weeds_none_in_area(bridge, fake_proxy):
    fake_proxy.observe_returns = _player_obs()
    fake_proxy.surroundings_returns = [make_tile(10, 10)]  # empty
    res = registry.call("clear_weeds_nearby")
    assert res.ok
    assert res.data["cleared"] == 0


def test_chop_trees_no_axe(bridge, fake_proxy):
    fake_proxy.observe_returns = _player_obs(inventory=[{"Name": "Hoe", "Quantity": 1}])
    res = registry.call("chop_trees_nearby")
    assert not res.ok
    assert res.reason == "no_axe"


def test_chop_trees_none(bridge, fake_proxy):
    fake_proxy.observe_returns = _player_obs()
    fake_proxy.surroundings_returns = [make_tile(10, 10)]
    res = registry.call("chop_trees_nearby")
    assert res.ok
    assert res.data["chopped"] == 0


def test_chop_trees_basic(bridge, fake_proxy, monkeypatch):
    """Trees take multiple swings; verify the multi-swing helper works.

    The classifier looks at terrain_at_tile for trees.
    We mock get_tile_info to return 'tree' for the first 2 calls per tile,
    then empty (felled) on the 3rd."""
    fake_proxy.observe_returns = _player_obs(x=10, y=10)
    fake_proxy.surroundings_returns = [
        make_tile(11, 10, terrain_at_tile="StardewValley.TerrainFeatures.Tree"),
    ]
    fake_proxy.post_message_returns = {"move%": "true", "move_relative%": "true"}

    # Override get_tile_info on the FakeProxy to simulate tree falling after 3 hits
    swing_count = {"n": 0}
    original_gti = fake_proxy.get_tile_info

    def gti(x, y):
        swing_count["n"] += 1
        if swing_count["n"] >= 3:
            return '{"position": [' + str(x) + ',' + str(y) + '], "terrain_at_tile": ""}'
        return '{"position": [' + str(x) + ',' + str(y) + '], "terrain_at_tile": "StardewValley.TerrainFeatures.Tree"}'

    monkeypatch.setattr(fake_proxy, "get_tile_info", gti)

    res = registry.call("chop_trees_nearby", {"radius": 4, "max_count": 1})
    assert res.ok
    assert res.data["chopped"] == 1
    assert res.data["total_swings"] >= 1


def test_mine_stones_no_pickaxe(bridge, fake_proxy):
    fake_proxy.observe_returns = _player_obs(inventory=[{"Name": "Hoe", "Quantity": 1}])
    res = registry.call("mine_stones_nearby")
    assert not res.ok
    assert res.reason == "no_pickaxe"


def test_mine_stones_basic(bridge, fake_proxy, monkeypatch):
    fake_proxy.observe_returns = _player_obs(x=10, y=10)
    fake_proxy.surroundings_returns = [
        make_tile(11, 10, object_at_tile="Stone"),
        make_tile(12, 10, object_at_tile="Stone"),
    ]
    fake_proxy.post_message_returns = {"move%": "true", "move_relative%": "true"}

    # Stones break in 1 hit — get_tile_info returns empty after first call
    call_count = {"n": 0}

    def gti(x, y):
        call_count["n"] += 1
        return '{"position": [' + str(x) + ',' + str(y) + '], "object_at_tile": ""}'

    monkeypatch.setattr(fake_proxy, "get_tile_info", gti)
    res = registry.call("mine_stones_nearby", {"radius": 4, "max_count": 5})
    assert res.ok
    assert res.data["mined"] == 2
    assert res.data["total_swings"] >= 2


def test_registry_has_cleanup_tools():
    names = {t.name for t in registry.all()}
    assert {"chop_trees_nearby", "clear_weeds_nearby", "mine_stones_nearby"}.issubset(names)
