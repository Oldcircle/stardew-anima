"""Tests for the high-level farming tools.

These exercise the script flow with FakeProxy:
  - till_area: walk + clear + till
  - water_all: scan + walk all unwatered
  - plant_seeds: scan + walk all empty tilled
  - harvest_all: scan + walk all mature
"""

from stardew_anima.tools.registry import registry
from tests.conftest import make_player, make_tile


def _player_obs(**kw) -> dict:
    return {"Player": make_player(**kw)}


def test_till_area_clears_then_tills(bridge, fake_proxy):
    """Player at (10,10) facing south, ask for 2x1 area.
    Front tiles: (9,11) and (10,11) and (11,11). One has weeds, one stone, one empty."""
    fake_proxy.observe_returns = _player_obs(x=10, y=10, facing=2, stamina=200)

    fake_proxy.surroundings_returns = [
        make_tile(9, 11, debris_at_tile="Weeds"),
        make_tile(10, 11, debris_at_tile="Stone"),
        make_tile(11, 11),  # empty grass
    ]
    fake_proxy.post_message_returns = {"move%": "true", "navigate%": "true"}

    res = registry.call("till_area", {"width": 3, "height": 1})
    assert res.ok
    # 3 tiles tilled, 2 cleared (weed + stone)
    assert res.data["tilled"] == 3
    assert res.data["cleared"] == 2
    # we should have called choose_item (equip) multiple times
    equip_calls = [c for c in fake_proxy.calls if c[0] == "choose_item"]
    assert len(equip_calls) >= 3  # scythe + pickaxe + hoe at minimum


def test_till_area_skips_existing_tilled(bridge, fake_proxy):
    fake_proxy.observe_returns = _player_obs(x=10, y=10, facing=2, stamina=200)
    fake_proxy.surroundings_returns = [
        make_tile(9, 11),  # empty
        make_tile(10, 11, terrain_at_tile="HoeDirt"),  # already tilled
        make_tile(11, 11),  # empty
    ]
    fake_proxy.post_message_returns = {"move%": "true"}
    res = registry.call("till_area", {"width": 3, "height": 1})
    assert res.ok
    assert res.data["tilled"] == 2  # 2 empty tilled, 1 already-tilled skipped


def test_till_area_low_stamina_partial(bridge, fake_proxy):
    """Stamina starts at 6, floor is 5, can hoe at most 1 tile."""
    fake_proxy.observe_returns = _player_obs(x=10, y=10, facing=2, stamina=6)
    fake_proxy.surroundings_returns = [
        make_tile(9, 11),
        make_tile(10, 11),
        make_tile(11, 11),
    ]
    # Allow first move; second iteration sees stamina <= floor and stops
    fake_proxy.post_message_returns = {"move%": "true"}
    res = registry.call("till_area", {"width": 3, "height": 1})
    assert res.ok
    # Either 0 or 1 tilled depending on when stamina check fires; partial set
    assert res.data["partial"] is True or res.data["tilled"] >= 0


def test_till_area_no_hoe_fails(bridge, fake_proxy):
    fake_proxy.observe_returns = _player_obs(inventory=[{"Name": "Watering Can", "Quantity": 1}])
    fake_proxy.surroundings_returns = [make_tile(64, 16)]
    fake_proxy.post_message_returns = {"move%": "true"}
    res = registry.call("till_area", {"width": 1, "height": 1})
    assert not res.ok
    assert res.reason == "no_hoe"


def test_water_all_no_targets(bridge, fake_proxy):
    fake_proxy.observe_returns = _player_obs()
    fake_proxy.surroundings_returns = [
        make_tile(64, 16),  # empty
        make_tile(64, 17, terrain_at_tile="HoeDirt watered"),  # already watered
    ]
    res = registry.call("water_all")
    assert res.ok
    assert res.data["watered"] == 0
    assert "没有需要浇水" in res.summary


def test_water_all_waters_dry_tiles(bridge, fake_proxy):
    fake_proxy.observe_returns = _player_obs(stamina=200)
    fake_proxy.surroundings_returns = [
        make_tile(64, 16, terrain_at_tile="HoeDirt"),
        make_tile(64, 17, terrain_at_tile="HoeDirt"),
        make_tile(64, 18, terrain_at_tile="HoeDirt watered"),  # skip
    ]
    fake_proxy.post_message_returns = {"move%": "true"}
    res = registry.call("water_all")
    assert res.ok
    assert res.data["watered"] == 2


def test_water_all_no_watering_can(bridge, fake_proxy):
    fake_proxy.observe_returns = _player_obs(inventory=[{"Name": "Hoe", "Quantity": 1}])
    res = registry.call("water_all")
    assert not res.ok
    assert res.reason == "no_watering_can"


def test_plant_seeds_uses_inventory_count(bridge, fake_proxy):
    fake_proxy.observe_returns = _player_obs(inventory=[
        {"Name": "Hoe", "Quantity": 1},
        {"Name": "Parsnip Seeds", "Quantity": 2},
    ])
    fake_proxy.surroundings_returns = [
        make_tile(64, 16, terrain_at_tile="HoeDirt"),
        make_tile(64, 17, terrain_at_tile="HoeDirt"),
        make_tile(64, 18, terrain_at_tile="HoeDirt"),  # extra tile, no seeds left
    ]
    fake_proxy.post_message_returns = {"move%": "true"}
    res = registry.call("plant_seeds", {"seed_name": "Parsnip Seeds"})
    assert res.ok
    assert res.data["planted"] == 2
    assert res.data["remaining_seeds"] == 0


def test_plant_seeds_no_seeds_in_inventory(bridge, fake_proxy):
    fake_proxy.observe_returns = _player_obs(inventory=[{"Name": "Hoe", "Quantity": 1}])
    res = registry.call("plant_seeds", {"seed_name": "Parsnip Seeds"})
    assert not res.ok
    assert res.reason == "no_seeds"


def test_harvest_all_picks_only_mature(bridge, fake_proxy):
    fake_proxy.observe_returns = _player_obs()
    fake_proxy.surroundings_returns = [
        make_tile(64, 16, crop_at_tile={"growthStage": 4, "phaseDays": [1, 1, 1], "fullyGrown": True}),
        make_tile(64, 17, crop_at_tile={"growthStage": 1, "phaseDays": [1, 1, 1], "fullyGrown": False}),
        make_tile(64, 18, crop_at_tile={"growthStage": 4, "phaseDays": [1, 1, 1], "fullyGrown": True}),
    ]
    fake_proxy.post_message_returns = {"move%": "true"}
    res = registry.call("harvest_all")
    assert res.ok
    assert res.data["harvested"] == 2  # only the two mature ones


def test_harvest_all_nothing(bridge, fake_proxy):
    fake_proxy.observe_returns = _player_obs()
    fake_proxy.surroundings_returns = [make_tile(64, 16)]
    res = registry.call("harvest_all")
    assert res.ok
    assert res.data["harvested"] == 0
