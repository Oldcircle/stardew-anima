"""Shared pytest fixtures.

`FakeProxy` mimics StarDojo's ActionProxy enough that all tools can be
exercised end-to-end without a real game. The key knobs:

  * ``observe_returns`` — fixed dict for one-shot tests
  * ``observe_sequence`` — list[dict] popped FIFO so multi-step tools see
    state evolve (e.g. moving and re-observing)
  * ``surroundings_returns`` — what get_surroundings should yield (already
    JSON-string-list of tile dicts, matching StarDojo's wire format)
  * ``post_message_returns`` — prefix → response map for raw socket commands
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

import pytest

from stardew_anima.bridge import Bridge
from stardew_anima.bridge.proxy import set_bridge


@dataclass
class FakeProxy:
    port: int = 10783
    calls: list[tuple[str, tuple, dict]] = field(default_factory=list)
    move_returns: bool = True
    observe_returns: dict[str, Any] = field(default_factory=dict)
    observe_sequence: list[dict[str, Any]] = field(default_factory=list)
    surroundings_returns: list[dict[str, Any]] = field(default_factory=list)
    post_message_returns: dict[str, str] = field(default_factory=dict)
    last_post_message: str | None = None
    _use_real_socket: bool = False

    def _rec(self, name: str, *a, **kw):
        self.calls.append((name, a, kw))

    def move(self, x, y):
        self._rec("move", x, y)
        return self.move_returns

    def move_step(self, direction):
        self._rec("move_step", direction)

    def turn(self, direction):
        self._rec("turn", direction)

    def use(self, direction=0):
        self._rec("use", direction)

    def interact(self, direction):
        self._rec("interact", direction)

    def choose_item(self, slot_index):
        self._rec("choose_item", slot_index)

    def choose_option(self, option_index, quantity=None, direction=None):
        self._rec("choose_option", option_index, quantity, direction)

    def observe(self):
        self._rec("observe")
        if self.observe_sequence:
            return self.observe_sequence.pop(0)
        return self.observe_returns

    def get_surroundings(self, size):
        self._rec("get_surroundings", size)
        # StarDojo returns a JSON string of a list of JSON strings.
        return json.dumps([json.dumps(t) for t in self.surroundings_returns])

    fish_auto_result: dict | None = None

    def fish_auto(self):
        """Test seam: bypass the C# autopilot and return a canned result."""
        return self.fish_auto_result or {"ok": False, "reason": "no_catch"}

    def get_tile_info(self, x, y):
        self._rec("get_tile_info", x, y)
        for t in self.surroundings_returns:
            pos = t.get("position")
            if isinstance(pos, list) and len(pos) >= 2 and pos[0] == x and pos[1] == y:
                return json.dumps(t)
        return ""

    def _post_message(self, message, print_message=True):
        self._rec("_post_message", message)
        self.last_post_message = message
        # Auto-teleport: when a move command "succeeds" in the fake, advance the
        # player position in the static observe_returns so subsequent tool steps
        # see themselves adjacent to the next target. This makes multi-step
        # batch tools (till_area, water_all) testable without scripting every
        # observe by hand.
        for prefix, ret in self.post_message_returns.items():
            if message.startswith(prefix):
                if ret == "true" and prefix in {"move%", "move_relative%"}:
                    self._teleport_from_message(message, prefix)
                return ret
        return "true"

    def _teleport_from_message(self, message: str, prefix: str) -> None:
        try:
            args = message[len(prefix):].split("%")
            x = int(args[0])
            y = int(args[1])
        except (ValueError, IndexError):
            return
        if prefix == "move_relative%":
            cur = self.observe_returns.get("Player", {}).get("Position") or {"X": 0, "Y": 0}
            x = int(cur.get("X", 0)) + x
            y = int(cur.get("Y", 0)) + y
        # update both observe_returns and any remaining sequence entries so
        # whichever path the test uses sees the new coords
        for blob in [self.observe_returns, *self.observe_sequence]:
            if isinstance(blob, dict):
                p = blob.setdefault("Player", {})
                p.setdefault("Position", {})
                p["Position"]["X"] = x
                p["Position"]["Y"] = y


@pytest.fixture
def fake_proxy() -> FakeProxy:
    return FakeProxy()


@pytest.fixture
def bridge(fake_proxy: FakeProxy):
    b = Bridge(fake_proxy)
    set_bridge(b)
    yield b
    set_bridge(None)


# ---- helpers tests can compose -------------------------------------------


def make_player(
    *,
    location: str = "Farm",
    x: int = 64,
    y: int = 15,
    facing: int = 2,
    stamina: float = 270,
    money: int = 500,
    inventory: list[dict] | None = None,
    current_item: str = "Hoe",
) -> dict:
    """Build a Player blob matching the real schema."""
    if inventory is None:
        inventory = [
            {"Name": "Hoe", "Quantity": 1},
            {"Name": "Watering Can", "Quantity": 1},
            {"Name": "Pickaxe", "Quantity": 1},
            {"Name": "Axe", "Quantity": 1},
            {"Name": "Scythe", "Quantity": 1},
            {"Name": "Parsnip Seeds", "Quantity": 15},
            {"Name": "Bread", "Quantity": 2},
        ]
    return {
        "Name": "Test",
        "Health": 100,
        "Stamina": stamina,
        "Money": money,
        "Location": location,
        "Position": {"X": x, "Y": y},
        "FacingDirection": facing,
        "Inventory": inventory,
        "CurrentInventory": {"Index": 0, "CurrentItem": current_item},
    }


def make_tile(x: int, y: int, **fields) -> dict:
    """Build a SurroundingsData tile dict.

    Defaults: empty walkable grass.
    Override with terrain_at_tile / debris_at_tile / crop_at_tile / etc.
    """
    base = {
        "position": [x, y],
        "object_at_tile": "",
        "terrain_at_tile": "",
        "building_info": "",
        "tile_properties": "",
        "crop_at_tile": None,
        "debris_at_tile": "",
        "furniture_at_tile": "",
        "exit_info": "",
        "npc_info": "",
        "placeable": True,
    }
    base.update(fields)
    return base
