"""Tests for the equip tool."""

from stardew_anima.tools.registry import registry
from tests.conftest import make_player


def test_equip_by_exact_name(bridge, fake_proxy):
    fake_proxy.observe_returns = {"Player": make_player()}
    res = registry.call("equip", {"item_name": "Hoe"})
    assert res.ok
    assert res.data["slot"] == 0
    # bridge.select_slot calls proxy.choose_item
    assert ("choose_item", (0,), {}) in fake_proxy.calls


def test_equip_by_partial_name(bridge, fake_proxy):
    fake_proxy.observe_returns = {"Player": make_player()}
    res = registry.call("equip", {"item_name": "watering"})
    assert res.ok
    # Watering Can is slot 1 in default inventory
    assert res.data["name"] == "Watering Can"


def test_equip_missing(bridge, fake_proxy):
    fake_proxy.observe_returns = {"Player": make_player(inventory=[{"Name": "Hoe", "Quantity": 1}])}
    res = registry.call("equip", {"item_name": "Diamond"})
    assert not res.ok
    assert res.reason == "item_not_found"


def test_equip_missing_arg(bridge):
    res = registry.call("equip", {})
    assert not res.ok
    assert res.reason == "missing_arg"
