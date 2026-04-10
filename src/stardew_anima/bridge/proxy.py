"""Thin wrapper around StarDojo's ``ActionProxy``.

Why a wrapper? StarDojo's API is procedural and uses %-delimited socket strings.
We want a clean Python surface that:

  * is mockable in unit tests (no real socket)
  * normalizes return values
  * centralizes "send command + parse response" so tools stay terse

The ``Bridge`` class is the only place that talks to StarDojo. Everything above
this layer (tools, server) imports ``Bridge``.

Direction encoding (StarDojo convention):
    0=up  1=right  2=down  3=left
"""

from __future__ import annotations

from typing import Any, Protocol

DIRECTIONS = {"up": 0, "right": 1, "down": 2, "left": 3, "north": 0, "east": 1, "south": 2, "west": 3}


class _ActionProxyLike(Protocol):
    def move(self, x: int, y: int) -> bool: ...
    def move_step(self, direction: int) -> None: ...
    def turn(self, direction: int) -> None: ...
    def use(self, direction: int = 0) -> None: ...
    def interact(self, direction: int) -> None: ...
    def choose_item(self, slot_index: int) -> None: ...
    def choose_option(self, option_index: int, quantity: int | None = None, direction: int | None = None) -> None: ...
    def observe(self) -> Any: ...
    def get_surroundings(self, size: int) -> str: ...
    def get_tile_info(self, x: int, y: int) -> str: ...


def parse_direction(d: str | int) -> int:
    if isinstance(d, int):
        if 0 <= d <= 3:
            return d
        raise ValueError(f"direction int must be 0..3, got {d}")
    key = d.strip().lower()
    if key not in DIRECTIONS:
        raise ValueError(f"unknown direction {d!r}; expected one of {sorted(set(DIRECTIONS))}")
    return DIRECTIONS[key]


class Bridge:
    """High-level adapter wrapping ``ActionProxy``.

    In production, ``proxy`` is a real ``stardojo.env.actions.ActionProxy``.
    In tests, inject any object matching ``_ActionProxyLike``.
    """

    def __init__(self, proxy: _ActionProxyLike):
        self.proxy = proxy

    # ---- movement -------------------------------------------------------

    def face(self, direction: str | int) -> None:
        self.proxy.turn(parse_direction(direction))

    def step(self, direction: str | int) -> None:
        # StarDojo move_step uses 1..4
        self.proxy.move_step(parse_direction(direction) + 1)

    def move_relative(self, dx: int, dy: int) -> bool:
        # Bypass the StarDojo Python wrapper (which hard-codes a 30s timeout
        # and can spuriously fail when the OS throttles game ticks). We talk to
        # the C# move_relative API directly with a generous timeout.
        resp = self._raw(f"move_relative%{dx}%{dy}", timeout=300)
        return resp is not None and resp.lower() == "true"

    def move_to_tile(self, x: int, y: int) -> bool:
        """Auto-path to absolute tile (x, y) in the current location."""
        resp = self._raw(f"move%{x}%{y}", timeout=300)
        return resp is not None and resp.lower() == "true"

    def navigate_to(self, location_name: str) -> bool:
        """Walk to whichever warp on this map exits to ``location_name``."""
        resp = self._raw(f"navigate%{location_name}", timeout=600)
        return resp is not None and resp.lower() == "true"

    def navigate_chain(self, target_location: str, max_hops: int = 5) -> bool:
        """Cross-map pathfinding to ``target_location``.

        Handles two layers:
          * **Outdoor warps** — BFS through ``map_graph.ADJACENCY``, then
            issue ``navigate%X`` for each hop.
          * **Indoor buildings** — if the target is in ``DOOR_ENTRIES``,
            recursively navigate to the parent outdoor map first, then walk
            to the door tile and interact.

        Returns True if we end up at ``target_location``, False otherwise.
        """
        from . import map_graph

        cur_loc = self._current_location_name()
        if cur_loc == target_location:
            return True

        # Indoor target — go to parent map then trigger door
        door = map_graph.DOOR_ENTRIES.get(target_location)
        if door is not None:
            if not self.navigate_chain(door["parent"]):
                return False
            sx = int(door["stand_x"])
            sy = int(door["stand_y"])
            if not self.move_to_tile(sx, sy):
                return False
            self.face(door["door_dir"])
            from .proxy import parse_direction  # local to avoid cycle on re-import
            facing = parse_direction(door["door_dir"])
            self.proxy.interact(facing)
            # Stardew warps fire on the next game tick, not synchronously with
            # the interact call. Give the game a moment + retry the location
            # check a few times before giving up.
            import time as _t

            for _ in range(6):
                _t.sleep(0.5)
                if self._current_location_name() == target_location:
                    return True
            return False

        # Outdoor target — direct hop or BFS
        if self.navigate_to(target_location):
            return self._current_location_name() == target_location
        path = map_graph.shortest_path(cur_loc, target_location)
        if not path:
            return False
        for hop in path[1:]:
            if not self.navigate_to(hop):
                return False
        return self._current_location_name() == target_location

    def _current_location_name(self) -> str:
        return str(self.observe().get("Player", {}).get("Location", ""))

    def _raw(self, message: str, timeout: float = 30.0) -> str | None:
        """Single dispatch point for raw commands.

        If the underlying proxy provides ``_post_message`` (the test fake), use
        it so unit tests can intercept the call. Otherwise open our own socket
        with a custom timeout, since StarDojo's ``_post_message`` hard-codes
        a 5s default for anything not matching ``move``/``observe``/``wait_for_server``."""
        if hasattr(self.proxy, "_post_message") and not getattr(self.proxy, "_use_real_socket", True):
            return self.proxy._post_message(message)
        return self._send_raw(message, timeout)

    def _send_raw(self, message: str, timeout: float = 30.0) -> str | None:
        import socket as _socket

        port = getattr(self.proxy, "port", None)
        if port is None:
            return None
        sock = _socket.socket(_socket.AF_INET, _socket.SOCK_STREAM)
        sock.settimeout(timeout)
        try:
            sock.connect(("127.0.0.1", port))
            sock.sendall(message.encode("utf-8"))
            chunks: list[str] = []
            while True:
                data = sock.recv(4096)
                if not data:
                    break
                chunks.append(data.decode("utf-8", errors="replace"))
                if "".join(chunks).endswith("<EOF>"):
                    break
            full = "".join(chunks)
            return full[:-5] if full.endswith("<EOF>") else full
        except (OSError, _socket.timeout):
            return None
        finally:
            sock.close()

    def _send_raw(self, message: str, timeout: float = 30.0) -> str | None:
        """Send a raw command via our own socket with a configurable timeout.

        StarDojo's ``_post_message`` only bumps the timeout for messages whose
        text contains ``move`` / ``observe`` / ``wait_for_server``; everything
        else gets the 5-second default. Cross-map navigation (``navigate%X``)
        and absolute pathfinding (``move%X%Y``) routinely take 30–120 seconds
        of real wall time, so we route them through this helper.
        """
        import socket as _socket

        try:
            port = getattr(self.proxy, "port")
        except AttributeError:
            return None

        sock = _socket.socket(_socket.AF_INET, _socket.SOCK_STREAM)
        sock.settimeout(timeout)
        try:
            sock.connect(("127.0.0.1", port))
            sock.sendall(message.encode("utf-8"))
            chunks: list[str] = []
            while True:
                data = sock.recv(4096)
                if not data:
                    break
                chunks.append(data.decode("utf-8", errors="replace"))
                if "".join(chunks).endswith("<EOF>"):
                    break
            full = "".join(chunks)
            return full[:-5] if full.endswith("<EOF>") else full
        except (OSError, _socket.timeout):
            return None
        finally:
            sock.close()

    # ---- inventory ------------------------------------------------------

    def select_slot(self, slot_index: int) -> None:
        self.proxy.choose_item(slot_index)

    # ---- interactions ---------------------------------------------------

    def use(self) -> None:
        # IMPORTANT: bypass StarDojo's Python `use(direction)` wrapper. That
        # wrapper calls `self.turn(direction)` internally before sending "use",
        # which silently overrides whatever direction we just set via `face()`.
        # We send the raw "use" socket command so the C# side reads the
        # player's *current* facing direction (the one we just set).
        self.proxy._post_message("use")

    def interact(self, direction: str | int) -> None:
        self.proxy.interact(parse_direction(direction))

    def choose_option(self, option_index: int, quantity: int | None = None, direction: int | None = None) -> None:
        self.proxy.choose_option(option_index, quantity, direction)

    # ---- observation ----------------------------------------------------

    def observe(self) -> dict[str, Any]:
        result = self.proxy.observe()
        if result is None:
            return {}
        # observe_v2 returns a JSON string over the socket; older observe uses
        # mmap and returns a CaseInsensitiveDict directly. Handle both.
        if isinstance(result, str):
            import json

            try:
                return json.loads(result)
            except json.JSONDecodeError:
                return {}
        return dict(result)

    def get_surroundings(self, size: int = 3) -> str:
        return self.proxy.get_surroundings(size)

    def get_surroundings_parsed(self, size: int = 8) -> list[dict[str, Any]]:
        """Return surroundings as a list of tile dicts.

        StarDojo's `get_surroundings` returns a list of JSON-encoded strings
        (one per tile), not a parsed structure. We unwrap them here so callers
        get a clean ``[{position, terrain_at_tile, crop_at_tile, ...}]``.
        """
        import json

        raw = self.get_surroundings(size)
        if not raw:
            return []
        try:
            outer = json.loads(raw)
        except json.JSONDecodeError:
            return []
        out: list[dict[str, Any]] = []
        for entry in outer:
            if isinstance(entry, str):
                try:
                    out.append(json.loads(entry))
                except json.JSONDecodeError:
                    continue
            elif isinstance(entry, dict):
                out.append(entry)
        return out

    def fish_auto(self) -> dict[str, Any]:
        """Trigger the C# mod's full-auto fishing flow.

        The mod handles cast power, bite detection, hook timing, and the
        BobberBar minigame entirely on the game thread. Returns a parsed
        result dict ``{ok, reason, fish_name, quantity, rod}``.
        """
        import json
        # Test seam: FakeProxy may expose its own fish_auto.
        if hasattr(self.proxy, "fish_auto"):
            return self.proxy.fish_auto()
        resp = self._raw("fish_auto", timeout=120)
        if not resp:
            return {"ok": False, "reason": "no_response"}
        try:
            return json.loads(resp)
        except json.JSONDecodeError:
            return {"ok": False, "reason": "bad_response", "raw": resp[:200]}

    def get_tile_info(self, x: int, y: int) -> dict[str, Any]:
        """Single-tile snapshot. Wraps StarDojo's get_tile_info and parses JSON."""
        import json

        raw = self.proxy.get_tile_info(x, y)
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return {}


# ---------------------------------------------------------------------------
# lazy global accessor — used by MCP server entry point


_BRIDGE: Bridge | None = None


def get_bridge() -> Bridge:
    global _BRIDGE
    if _BRIDGE is not None:
        return _BRIDGE
    from .stardojo_loader import ensure_on_path

    ensure_on_path()
    from actions import ActionProxy  # type: ignore  # noqa: E402

    import os

    port = int(os.environ.get("STARDOJO_PORT", "6000"))
    proxy = ActionProxy(port=port)
    _BRIDGE = Bridge(proxy)
    return _BRIDGE


def set_bridge(bridge: Bridge | None) -> None:
    """Test seam: install or clear the global bridge."""
    global _BRIDGE
    _BRIDGE = bridge
