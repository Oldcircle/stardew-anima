"""Bridge — verifies direction parsing + that high-level methods call the
right ActionProxy primitives with the right encoded ints."""

import pytest

from stardew_anima.bridge.proxy import Bridge, parse_direction


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("north", 0), ("east", 1), ("south", 2), ("west", 3),
        ("up", 0), ("right", 1), ("down", 2), ("left", 3),
        ("NORTH", 0), (" East ", 1),
        (0, 0), (3, 3),
    ],
)
def test_parse_direction_ok(raw, expected):
    assert parse_direction(raw) == expected


@pytest.mark.parametrize("bad", ["nowhere", "northeast", -1, 4, 99])
def test_parse_direction_bad(bad):
    with pytest.raises(ValueError):
        parse_direction(bad)


def test_face_calls_turn(fake_proxy):
    Bridge(fake_proxy).face("east")
    assert fake_proxy.calls == [("turn", (1,), {})]


def test_step_translates_to_one_based(fake_proxy):
    # StarDojo move_step uses 1..4 (we use 0..3 internally)
    Bridge(fake_proxy).step("south")
    assert fake_proxy.calls == [("move_step", (3,), {})]


def test_move_relative_returns_bool(fake_proxy):
    # move_relative now bypasses the wrapper's move() and goes through the
    # raw socket path so it can use a generous timeout.
    fake_proxy.post_message_returns = {"move_relative%": "true"}
    assert Bridge(fake_proxy).move_relative(2, -1) is True
    assert fake_proxy.last_post_message == "move_relative%2%-1"


def test_use_sends_raw_use_command(fake_proxy):
    """Bridge.use bypasses StarDojo's use(direction) wrapper to avoid the
    wrapper's hidden turn(direction) side effect that would override face()."""
    Bridge(fake_proxy).use()
    assert ("_post_message", ("use",), {}) in fake_proxy.calls


def test_observe_returns_dict(fake_proxy):
    fake_proxy.observe_returns = {"Player": {"Name": "yb"}}
    out = Bridge(fake_proxy).observe()
    assert out == {"Player": {"Name": "yb"}}


def test_observe_none_safe(fake_proxy):
    class P(type(fake_proxy)):
        def observe(self):
            self.calls.append(("observe", (), {}))
            return None

    p = P()
    assert Bridge(p).observe() == {}
