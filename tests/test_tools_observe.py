"""Tests for the observe / check_farm_state / check_inventory tools."""

from stardew_anima.tools.registry import registry
from tests.conftest import make_player, make_tile


def test_observe_returns_summary(bridge, fake_proxy):
    fake_proxy.observe_returns = {
        "Player": make_player(),
        "GameState": {"Time": 600, "DayOfMonth": 1, "Season": "spring", "Weather": "Sunny"},
    }
    res = registry.call("observe")
    assert res.ok
    assert "Farm" in res.summary
    assert "06:00" in res.summary
    assert "270" in res.summary  # stamina


def test_check_farm_state_aggregates(bridge, fake_proxy):
    fake_proxy.observe_returns = {"Player": make_player()}
    fake_proxy.surroundings_returns = [
        make_tile(60, 14, terrain_at_tile="HoeDirt"),
        make_tile(60, 15, terrain_at_tile="HoeDirt"),
        make_tile(60, 16, terrain_at_tile="HoeDirt watered"),
        make_tile(61, 14, debris_at_tile="Weeds"),
        make_tile(61, 15, debris_at_tile="Stone"),
        make_tile(61, 16),  # empty
    ]
    res = registry.call("check_farm_state", {"radius": 6})
    assert res.ok
    assert res.data["tilled_dry"] == 2
    assert res.data["tilled_watered"] == 1
    assert res.data["needs_water"] == 2
    assert res.data["debris_total"] == 2
    assert "Farm" in res.summary
    assert "已开垦" in res.summary


def test_check_inventory_groups_by_category(bridge, fake_proxy):
    fake_proxy.observe_returns = {
        "Player": make_player(
            inventory=[
                {"Name": "Hoe", "Quantity": 1},
                {"Name": "Parsnip Seeds", "Quantity": 15},
                {"Name": "Bread", "Quantity": 2},
            ],
            current_item="Hoe",
        )
    }
    res = registry.call("check_inventory")
    assert res.ok
    assert "Hoe" in res.summary
    assert "Parsnip Seeds" in res.summary
    assert res.data["current_item"] == "Hoe"
    cats = {i["name"]: i["category"] for i in res.data["items"]}
    assert cats["Hoe"] == "tool"
    assert cats["Parsnip Seeds"] == "seed"
    assert cats["Bread"] == "food"


def test_check_inventory_empty(bridge, fake_proxy):
    fake_proxy.observe_returns = {"Player": make_player(inventory=[])}
    res = registry.call("check_inventory")
    assert res.ok
    assert "空" in res.summary
