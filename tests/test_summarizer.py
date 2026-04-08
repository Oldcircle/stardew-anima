"""Summarizer — golden-ish text checks on a representative observe payload."""

from stardew_anima.obs import summarize_observation


def _sample_obs():
    return {
        "Player": {
            "Name": "yb",
            "Health": 100,
            "Stamina": 245,
            "Money": 850,
            "Location": "Farm",
            "Inventory": ["Hoe", "Watering Can", "Parsnip Seeds"],
        },
        "GameState": {
            "DayOfMonth": 12,
            "Season": "spring",
            "TimeOfDay": 930,
            "Weather": "Sunny",
        },
        "Farm": {"Crops": [{}, {}, {}]},
        "NPCs": [
            {"Name": "Abigail", "Location": "Farm"},
            {"Name": "Sebastian", "Location": "Mountain"},
        ],
        "CurrentMenuData": {},
    }


def test_summary_contains_core_fields():
    s = summarize_observation(_sample_obs())
    assert "Farm" in s
    assert "春 12日" in s
    assert "09:30" in s
    assert "Sunny" in s
    assert "体力 245" in s
    assert "¥850" in s
    assert "Hoe" in s
    assert "3 株" in s
    assert "Abigail" in s   # in same location as player
    assert "Sebastian" not in s  # different location → filtered


def test_summary_handles_empty():
    assert "[无观察数据" in summarize_observation(None)
    assert "[无观察数据" in summarize_observation({})


def test_summary_case_insensitive_keys():
    obs = {"player": {"location": "Town", "stamina": 50, "health": 80, "money": 0, "inventory": []}}
    s = summarize_observation(obs)
    assert "Town" in s
    assert "体力 50" in s


def test_summary_includes_open_menu():
    obs = _sample_obs()
    obs["CurrentMenuData"] = {"MenuType": "DialogueBox", "Details": "Hi there!"}
    s = summarize_observation(obs)
    assert "DialogueBox" in s
    assert "Hi there!" in s
