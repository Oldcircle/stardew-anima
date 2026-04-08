"""Survival (eat / sleep) and economy (ship) tool tests."""

from stardew_anima.tools.registry import registry
from tests.conftest import make_player


def test_eat_missing_arg(bridge):
    res = registry.call("eat", {})
    assert not res.ok
    assert res.reason == "missing_arg"


def test_eat_item_not_found(bridge, fake_proxy):
    fake_proxy.observe_returns = {"Player": make_player(inventory=[{"Name": "Hoe", "Quantity": 1}])}
    res = registry.call("eat", {"item_name": "Bread"})
    assert not res.ok


def test_eat_recovers_stamina(bridge, fake_proxy):
    """Two observe calls happen: before equip (stamina 100) and after use (stamina 150)."""
    fake_proxy.observe_sequence = [
        {"Player": make_player(stamina=100, inventory=[{"Name": "Bread", "Quantity": 2}])},  # initial read
        {"Player": make_player(stamina=100, inventory=[{"Name": "Bread", "Quantity": 2}])},  # _equip_by_name read
        {"Player": make_player(stamina=150, inventory=[{"Name": "Bread", "Quantity": 1}])},  # after use
    ]
    res = registry.call("eat", {"item_name": "Bread"})
    assert res.ok
    assert res.data["delta"] == 50


def test_sleep_from_farmhouse(bridge, fake_proxy):
    fake_proxy.observe_returns = {"Player": make_player(location="FarmHouse", x=8, y=10)}
    fake_proxy.post_message_returns = {"move%": "true", "navigate%": "true"}
    res = registry.call("sleep_until_morning")
    assert res.ok
    # turn(0) facing north, interact, choose_option called
    assert ("turn", (0,), {}) in fake_proxy.calls
    assert ("interact", (0,), {}) in fake_proxy.calls
    assert any(c[0] == "choose_option" for c in fake_proxy.calls)


def test_sleep_unreachable(bridge, fake_proxy):
    fake_proxy.observe_returns = {"Player": make_player(location="Mountain")}
    fake_proxy.post_message_returns = {"navigate%": "false", "move%": "false"}
    res = registry.call("sleep_until_morning")
    assert not res.ok
    assert res.reason == "cannot_enter_house"


def test_ship_missing_arg(bridge):
    res = registry.call("ship", {})
    assert not res.ok


def test_ship_item_not_found(bridge, fake_proxy):
    fake_proxy.observe_returns = {"Player": make_player(inventory=[{"Name": "Hoe", "Quantity": 1}])}
    fake_proxy.post_message_returns = {"navigate%": "true", "move%": "true"}
    res = registry.call("ship", {"item_name": "Parsnip"})
    assert not res.ok
    assert res.reason == "item_not_found"


def test_ship_full_quantity(bridge, fake_proxy):
    fake_proxy.observe_returns = {
        "Player": make_player(inventory=[{"Name": "Parsnip", "Quantity": 8}], x=70, y=14)
    }
    fake_proxy.post_message_returns = {"navigate%": "true", "move%": "true"}
    res = registry.call("ship", {"item_name": "Parsnip"})
    assert res.ok
    assert res.data["quantity"] == 8


def test_ship_specific_quantity(bridge, fake_proxy):
    fake_proxy.observe_returns = {
        "Player": make_player(inventory=[{"Name": "Parsnip", "Quantity": 8}], x=70, y=14)
    }
    fake_proxy.post_message_returns = {"navigate%": "true", "move%": "true"}
    res = registry.call("ship", {"item_name": "Parsnip", "quantity": 3})
    assert res.ok
    assert res.data["quantity"] == 3
