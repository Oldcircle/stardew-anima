"""Inventory parsing helpers — turn raw Player.Inventory into queryable items.

The high-level tools (equip, eat, give_gift, plant_seeds) all want to ask
"do I have item X, and if so what slot?" by name rather than index.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


# Categorize inventory items by name fragment so check_inventory can group them.
_TOOL_NAMES = {"axe", "hoe", "watering can", "pickaxe", "scythe", "fishing rod"}
_FOOD_HINTS = {"bread", "salad", "cookie", "soup", "pizza", "stew", "egg", "cheese", "milk", "sashimi", "sushi"}
_SEED_HINTS = {"seed", "starter", "sapling", "spore"}
_FORAGE_HINTS = {"mushroom", "salmonberry", "blackberry", "leek", "dandelion", "horseradish"}
_MINERAL_HINTS = {"ore", "stone", "geode", "quartz", "amethyst", "topaz", "emerald", "ruby", "diamond"}


@dataclass
class InventoryItem:
    slot: int
    name: str
    quantity: int

    @property
    def category(self) -> str:
        n = self.name.lower()
        if n in _TOOL_NAMES or "tool" in n:
            return "tool"
        if any(h in n for h in _SEED_HINTS):
            return "seed"
        if any(h in n for h in _FOOD_HINTS):
            return "food"
        if any(h in n for h in _MINERAL_HINTS):
            return "mineral"
        if any(h in n for h in _FORAGE_HINTS):
            return "forage"
        return "misc"


def parse_inventory(raw: list[Any] | None) -> list[InventoryItem]:
    """Convert raw Player.Inventory into ``InventoryItem`` instances.
    Empty slots (Name=None) are dropped — slot indices preserved as recorded."""
    if not raw:
        return []
    out: list[InventoryItem] = []
    for slot, entry in enumerate(raw):
        if not isinstance(entry, dict):
            continue
        name = entry.get("Name") or entry.get("name")
        if not name:
            continue
        qty_raw = entry.get("Quantity") or entry.get("quantity") or 1
        try:
            qty = int(qty_raw)
        except (TypeError, ValueError):
            qty = 1
        out.append(InventoryItem(slot=slot, name=str(name), quantity=qty))
    return out


def find_item_slot(
    inventory: list[InventoryItem],
    query: str,
) -> InventoryItem | None:
    """Find an inventory entry matching ``query`` by name.

    Match priority:
      1. exact case-insensitive match
      2. case-insensitive prefix match
      3. case-insensitive substring match

    Returns the first match in slot order, or None.
    """
    q = query.strip().lower()
    if not q:
        return None
    # 1. exact
    for item in inventory:
        if item.name.lower() == q:
            return item
    # 2. prefix
    for item in inventory:
        if item.name.lower().startswith(q):
            return item
    # 3. substring
    for item in inventory:
        if q in item.name.lower():
            return item
    return None
