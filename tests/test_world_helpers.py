"""Unit tests for the world helpers — tile classification, inventory parsing,
farm-state aggregation, facing rectangle math."""

from stardew_anima.world.tiles import (
    TileKind,
    classify_tile,
    parse_position,
    tiles_in_facing_rect,
)
from stardew_anima.world.inventory import (
    InventoryItem,
    find_item_slot,
    parse_inventory,
)
from stardew_anima.world.farm_state import scan_farm_state, summarize_farm_state


# ---- tile classification --------------------------------------------------


def _t(x, y, **kw):
    base = {
        "position": [x, y],
        "object_at_tile": "",
        "terrain_at_tile": "",
        "crop_at_tile": None,
        "debris_at_tile": "",
        "placeable": True,
    }
    base.update(kw)
    return base


def test_classify_empty_grass():
    assert classify_tile(_t(1, 1)).kind == TileKind.EMPTY


def test_classify_weed():
    assert classify_tile(_t(2, 2, debris_at_tile="Weeds")).kind == TileKind.DEBRIS_WEED


def test_classify_stone():
    assert classify_tile(_t(2, 2, debris_at_tile="Stone")).kind == TileKind.DEBRIS_STONE


def test_classify_twig():
    assert classify_tile(_t(2, 2, debris_at_tile="Twig")).kind == TileKind.DEBRIS_TWIG


def test_classify_tilled_dry():
    assert classify_tile(_t(3, 3, terrain_at_tile="HoeDirt")).kind == TileKind.TILLED_DRY


def test_classify_tilled_watered():
    tile = classify_tile(_t(3, 3, terrain_at_tile="HoeDirt watered"))
    assert tile.kind == TileKind.TILLED_WATERED


def test_classify_obstacle_when_not_placeable():
    assert classify_tile(_t(4, 4, placeable=False)).kind == TileKind.OBSTACLE


def test_classify_growing_crop_dict():
    crop = {"growthStage": 1, "phaseDays": [1, 1, 1, 1], "fullyGrown": False}
    assert classify_tile(_t(5, 5, crop_at_tile=crop)).kind == TileKind.CROP_GROWING


def test_classify_mature_crop_via_flag():
    crop = {"growthStage": 4, "phaseDays": [1, 1, 1, 1], "fullyGrown": True}
    assert classify_tile(_t(5, 5, crop_at_tile=crop)).kind == TileKind.CROP_MATURE


def test_classify_mature_crop_via_stage_count():
    crop = {"growthStage": 4, "phaseDays": [1, 1, 1, 1]}
    assert classify_tile(_t(5, 5, crop_at_tile=crop)).kind == TileKind.CROP_MATURE


def test_tile_helpers_is_tillable():
    assert classify_tile(_t(1, 1)).is_tillable
    assert classify_tile(_t(1, 1, debris_at_tile="Weeds")).is_tillable
    assert not classify_tile(_t(1, 1, placeable=False)).is_tillable


def test_tile_needs_water():
    assert classify_tile(_t(1, 1, terrain_at_tile="HoeDirt")).needs_water
    crop = {"growthStage": 1, "phaseDays": [1, 1, 1, 1]}
    assert classify_tile(_t(1, 1, crop_at_tile=crop)).needs_water


def test_parse_position_list_and_dict():
    assert parse_position({"position": [3, 5]}) == (3, 5)
    assert parse_position({"position": {"X": 7, "Y": 9}}) == (7, 9)
    assert parse_position({"position": "junk"}) is None


# ---- facing rectangle ----------------------------------------------------


def test_rect_facing_south_3x2():
    rect = tiles_in_facing_rect(10, 10, facing=2, width=3, height=2)
    assert rect == [
        (9, 11), (10, 11), (11, 11),
        (9, 12), (10, 12), (11, 12),
    ]


def test_rect_facing_north_3x2():
    rect = tiles_in_facing_rect(10, 10, facing=0, width=3, height=2)
    assert rect == [
        (9, 9), (10, 9), (11, 9),
        (9, 8), (10, 8), (11, 8),
    ]


def test_rect_facing_east_3x2():
    rect = tiles_in_facing_rect(10, 10, facing=1, width=3, height=2)
    assert (11, 10) in rect
    assert (12, 10) in rect
    assert len(rect) == 6


def test_rect_facing_west_3x2():
    rect = tiles_in_facing_rect(10, 10, facing=3, width=3, height=2)
    assert (9, 10) in rect
    assert (8, 10) in rect
    assert len(rect) == 6


def test_rect_zero_size_empty():
    assert tiles_in_facing_rect(0, 0, 0, 0, 0) == []


# ---- inventory parsing ----------------------------------------------------


def test_parse_inventory_skips_empty_slots():
    raw = [
        {"Name": "Hoe", "Quantity": 1},
        {"Name": None, "Quantity": None},
        {"Name": "Watering Can", "Quantity": 1},
    ]
    items = parse_inventory(raw)
    assert [(i.name, i.slot) for i in items] == [("Hoe", 0), ("Watering Can", 2)]


def test_parse_inventory_handles_none():
    assert parse_inventory(None) == []
    assert parse_inventory([]) == []


def test_find_item_exact_match():
    inv = [InventoryItem(0, "Hoe", 1), InventoryItem(1, "Watering Can", 1)]
    assert find_item_slot(inv, "Hoe").slot == 0
    assert find_item_slot(inv, "watering can").slot == 1


def test_find_item_prefix_match():
    inv = [InventoryItem(0, "Parsnip Seeds", 12)]
    assert find_item_slot(inv, "parsnip").slot == 0


def test_find_item_substring_match():
    inv = [InventoryItem(0, "Iridium Pickaxe", 1)]
    assert find_item_slot(inv, "pickaxe").slot == 0


def test_find_item_none():
    assert find_item_slot([], "anything") is None
    assert find_item_slot([InventoryItem(0, "Hoe", 1)], "amethyst") is None


def test_inventory_categories():
    items = parse_inventory([
        {"Name": "Hoe", "Quantity": 1},
        {"Name": "Parsnip Seeds", "Quantity": 5},
        {"Name": "Bread", "Quantity": 2},
        {"Name": "Diamond", "Quantity": 1},
    ])
    cats = {i.name: i.category for i in items}
    assert cats["Hoe"] == "tool"
    assert cats["Parsnip Seeds"] == "seed"
    assert cats["Bread"] == "food"
    assert cats["Diamond"] in {"mineral", "misc"}  # diamond not in our hint list, falls misc


# ---- farm state aggregation ----------------------------------------------


def test_scan_farm_state_counts():
    tiles = [
        classify_tile(_t(1, 1, terrain_at_tile="HoeDirt")),  # tilled_dry
        classify_tile(_t(1, 2, terrain_at_tile="HoeDirt watered")),  # tilled_watered
        classify_tile(_t(1, 3, debris_at_tile="Weeds")),  # weed
        classify_tile(_t(1, 4, debris_at_tile="Stone")),  # stone
        classify_tile(_t(1, 5)),  # empty
        classify_tile(_t(1, 6, crop_at_tile={"growthStage": 1, "phaseDays": [1, 1]})),  # growing
        classify_tile(_t(1, 7, crop_at_tile={"growthStage": 2, "phaseDays": [1, 1]})),  # mature
    ]
    state = scan_farm_state("Farm", 5, tiles)
    assert state.tilled_dry == 1
    assert state.tilled_watered == 1
    assert state.crops_growing == 1
    assert state.crops_mature == 1
    assert state.debris_weeds == 1
    assert state.debris_stones == 1
    assert state.empty_tillable == 1
    assert state.needs_water_count == 2  # tilled_dry + crops_growing


def test_summarize_farm_state_text():
    tiles = [classify_tile(_t(1, 1, terrain_at_tile="HoeDirt"))]
    state = scan_farm_state("Farm", 5, tiles)
    text = summarize_farm_state(state)
    assert "Farm" in text
    assert "已开垦" in text
