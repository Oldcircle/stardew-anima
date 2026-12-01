import json
import time

import pytest

from stardew_anima.tools.registry import registry


@pytest.fixture
def snapshot(tmp_path, monkeypatch):
    path = tmp_path / "farms.json"
    monkeypatch.setenv("STARDEW_FARM_SNAPSHOT", str(path))
    farms = {
        "Farm": {
            "status": "ok",
            "weather": "rain",
            "ignores_seasons": False,
            "soil": [
                {"x": 2, "y": 2, "watered": True, "crop": {"id": "24", "status": "ready"}},
                {"x": 3, "y": 2, "watered": False, "crop": {"id": "24", "status": "growing"}},
                {"x": 9, "y": 8, "watered": False, "crop": None},
            ],
            "objects": [{"x": 1, "y": 2, "kind": "sprinkler"}],
            "terrain": [],
            "buildings": [],
            "animals": [],
        },
        "IslandWest": {"status": "island_locked"},
    }
    payload = {"version": 1, "captured_at": int(time.time()), "status": "ok",
               "date": {"year": 1, "season": "spring", "day": 8, "time": 900}, "farms": farms}
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path, payload


def test_main_farm_returns_whole_map_summary_without_game_bridge(snapshot):
    result = registry.call("get_farm_overview")
    assert result.ok
    assert result.data["location"] == "Farm"
    assert result.data["ready_to_harvest"] == 1
    assert result.data["needs_water"] == 1
    assert result.data["empty_tilled"] == 1
    assert result.data["object_counts"] == {"sprinkler": 1}


def test_island_locked_is_distinct_from_empty_farm(snapshot):
    assert registry.call("get_island_farm_overview").reason == "island_locked"
    path, data = snapshot
    data["farms"]["IslandWest"] = {**data["farms"]["Farm"], "soil": [], "ignores_seasons": True}
    path.write_text(json.dumps(data), encoding="utf-8")
    result = registry.call("get_island_farm_overview")
    assert result.ok and result.data["ignores_seasons"]
    assert result.data["location"] == "IslandWest"
    assert result.data["ready_to_harvest"] == 0


def test_details_are_filtered_and_paginated(snapshot):
    result = registry.call("get_farm_overview", {"details": "soil", "offset": 1, "limit": 1})
    assert result.data["details"]["items"][0]["x"] == 3
    assert result.data["details"]["next_offset"] == 2
    assert registry.call("get_farm_overview", {"details": "bogus"}).reason == "bad_argument"


def test_old_missing_or_invalid_snapshot_is_not_an_empty_farm(snapshot):
    path, data = snapshot
    data["captured_at"] -= 120
    path.write_text(json.dumps(data), encoding="utf-8")
    assert registry.call("get_farm_overview").reason == "snapshot_stale"
    path.write_text("{}", encoding="utf-8")
    assert registry.call("get_farm_overview").reason == "snapshot_invalid"
    path.unlink()
    assert registry.call("get_farm_overview").reason == "snapshot_missing"


def test_unavailable_location_and_return_to_title(snapshot):
    path, data = snapshot
    data["farms"]["IslandWest"] = {"status": "location_unavailable"}
    path.write_text(json.dumps(data), encoding="utf-8")
    assert registry.call("get_island_farm_overview").reason == "location_unavailable"
    assert registry.call("get_farm_overview").ok

    data["status"] = "save_not_loaded"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert registry.call("get_farm_overview").reason == "save_not_loaded"


def test_incomplete_farm_data_returns_error(snapshot):
    path, data = snapshot
    del data["farms"]["Farm"]["soil"]
    path.write_text(json.dumps(data), encoding="utf-8")
    assert registry.call("get_farm_overview").reason == "snapshot_invalid"
