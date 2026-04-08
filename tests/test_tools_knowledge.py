"""Knowledge lookup tools — pure data, no bridge."""

from stardew_anima.tools.registry import registry
from tests.conftest import make_player


def test_lookup_seasonal_crops_explicit_season(bridge, fake_proxy):
    fake_proxy.observe_returns = {"Player": make_player(), "GameState": {"Season": "fall"}}
    res = registry.call("lookup_seasonal_crops", {"season": "spring"})
    assert res.ok
    names = [c["name"] for c in res.data["crops"]]
    assert "Parsnip" in names
    assert "Pumpkin" not in names


def test_lookup_seasonal_crops_uses_game_season(bridge, fake_proxy):
    fake_proxy.observe_returns = {"Player": make_player(), "GameState": {"Season": "summer"}}
    res = registry.call("lookup_seasonal_crops", {})
    names = [c["name"] for c in res.data["crops"]]
    assert "Tomato" in names


def test_lookup_crop_by_name():
    from stardew_anima.tools.registry import registry as r
    res = r.call("lookup_crop", {"name": "Parsnip"})
    assert res.ok
    assert res.data["growth_days"] == 4


def test_lookup_crop_by_seed_name():
    from stardew_anima.tools.registry import registry as r
    res = r.call("lookup_crop", {"name": "Parsnip Seeds"})
    assert res.ok
    assert res.data["name"] == "Parsnip"


def test_lookup_crop_unknown():
    from stardew_anima.tools.registry import registry as r
    res = r.call("lookup_crop", {"name": "Mythril Wheat"})
    assert not res.ok


def test_lookup_npc_known():
    from stardew_anima.tools.registry import registry as r
    res = r.call("lookup_npc", {"name": "Abigail"})
    assert res.ok
    assert "Amethyst" in res.summary
    assert "fall 13" in res.summary
    assert res.data["marriageable"] is True


def test_lookup_npc_case_insensitive():
    from stardew_anima.tools.registry import registry as r
    res = r.call("lookup_npc", {"name": "sebastian"})
    assert res.ok
    assert res.data["name"] == "Sebastian"


def test_lookup_npc_unknown():
    from stardew_anima.tools.registry import registry as r
    res = r.call("lookup_npc", {"name": "Nobody"})
    assert not res.ok
