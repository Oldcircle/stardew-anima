"""Tests for talk_to / give_gift / dialog options.

NPC interactions span observe → navigate → interact → choose → re-observe.
We use FakeProxy with observe_returns plus a small NPC list.
"""

from stardew_anima.tools.registry import registry
from tests.conftest import make_player


def _obs_with_npc(*, friendship_after_talk=None, **player_kw):
    """Build an observe with one NPC nearby. Tests can mutate the friendship
    field by setting `friendship_after_talk` — the post-interaction observe
    will report this value if reading via the proxy's observe_returns dict."""
    return {
        "Player": make_player(**player_kw),
        "NPCs": [
            {
                "Name": "Abigail",
                "Location": "Farm",
                "Friendship": friendship_after_talk if friendship_after_talk is not None else 0,
                "Position": [65, 15],
            }
        ],
        "CurrentMenuData": {"type": "No Menu"},
    }


def test_talk_to_npc_not_found(bridge, fake_proxy):
    fake_proxy.observe_returns = {"Player": make_player(), "NPCs": []}
    res = registry.call("talk_to", {"npc_name": "Abigail"})
    assert not res.ok
    assert res.reason == "npc_not_found"


def test_talk_to_missing_arg(bridge):
    res = registry.call("talk_to", {})
    assert not res.ok
    assert res.reason == "missing_arg"


def test_talk_to_completes_with_friendship_delta(bridge, fake_proxy):
    """First observe has friendship=0; later observes (after interact) have 12.
    The handler computes delta from these two reads."""
    before = _obs_with_npc(friendship_after_talk=0, x=64, y=15)
    after = _obs_with_npc(friendship_after_talk=12, x=64, y=15)
    # plenty of "after" entries so any extra observe in the loop is satisfied
    fake_proxy.observe_sequence = [before, before] + [after] * 20
    fake_proxy.post_message_returns = {"move%": "true", "navigate%": "true"}
    res = registry.call("talk_to", {"npc_name": "Abigail"})
    assert res.ok
    assert res.data["friendship_delta"] == 12
    assert "Abigail" in res.summary


def test_give_gift_missing_args(bridge):
    res = registry.call("give_gift", {"npc_name": "Abigail"})
    assert not res.ok
    assert res.reason == "missing_arg"


def test_give_gift_no_item(bridge, fake_proxy):
    fake_proxy.observe_returns = _obs_with_npc(
        inventory=[{"Name": "Hoe", "Quantity": 1}],
    )
    res = registry.call("give_gift", {"npc_name": "Abigail", "item_name": "Diamond"})
    assert not res.ok
    assert res.reason == "item_not_found"


def test_give_gift_loved_reaction(bridge, fake_proxy):
    """Friendship jump of +80 → 'loved'."""
    inv = [{"Name": "Diamond", "Quantity": 1}]
    before = _obs_with_npc(friendship_after_talk=0, inventory=inv)
    after = _obs_with_npc(friendship_after_talk=80, inventory=inv)
    fake_proxy.observe_sequence = [before, before] + [after] * 20
    fake_proxy.post_message_returns = {"move%": "true", "navigate%": "true"}
    res = registry.call("give_gift", {"npc_name": "Abigail", "item_name": "Diamond"})
    assert res.ok
    assert res.data["reaction"] == "loved"
    assert res.data["friendship_delta"] == 80


def test_give_gift_hated_reaction(bridge, fake_proxy):
    inv = [{"Name": "Trash", "Quantity": 1}]
    before = _obs_with_npc(friendship_after_talk=0, inventory=inv)
    after = _obs_with_npc(friendship_after_talk=-40, inventory=inv)
    fake_proxy.observe_sequence = [before, before] + [after] * 20
    fake_proxy.post_message_returns = {"move%": "true"}
    res = registry.call("give_gift", {"npc_name": "Abigail", "item_name": "Trash"})
    assert res.ok
    assert res.data["reaction"] == "hated"


def test_choose_dialog_option_dispatches(bridge, fake_proxy):
    res = registry.call("choose_dialog_option", {"option": 2, "quantity": 5})
    assert res.ok
    assert ("choose_option", (2, 5, None), {}) in fake_proxy.calls


def test_interact_in_direction_returns_menu(bridge, fake_proxy):
    fake_proxy.observe_returns = {
        "Player": make_player(),
        "CurrentMenuData": {"type": "DialogueBox", "details": "Hi!"},
    }
    res = registry.call("interact_in_direction", {"direction": "south"})
    assert res.ok
    assert "DialogueBox" in res.summary
