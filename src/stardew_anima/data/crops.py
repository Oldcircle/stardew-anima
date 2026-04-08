"""Minimal seed of crop data — Phase 2.5 hand-rolled.

Source: Stardew Valley Wiki (commonly known facts, no scraping).
Coverage: spring/summer/fall basic crops. Year-2 fruit trees, ginger,
ancient seeds and other specialty crops are intentionally left out for now.

Schema per crop:
  name        canonical inventory name
  seed_name   the seed item you plant
  seasons     list of seasons it grows in
  growth_days base days from plant to first harvest
  regrows     bool — does it keep producing after first harvest
  sell_price  base sell price (no quality bonus)
  buy_price   base seed price at Pierre's
"""

from __future__ import annotations

CROPS: list[dict] = [
    # ---- spring ----
    {"name": "Parsnip",     "seed_name": "Parsnip Seeds",     "seasons": ["spring"], "growth_days": 4,  "regrows": False, "sell_price": 35,  "buy_price": 20},
    {"name": "Potato",      "seed_name": "Potato Seeds",      "seasons": ["spring"], "growth_days": 6,  "regrows": False, "sell_price": 80,  "buy_price": 50},
    {"name": "Cauliflower", "seed_name": "Cauliflower Seeds", "seasons": ["spring"], "growth_days": 12, "regrows": False, "sell_price": 175, "buy_price": 80},
    {"name": "Garlic",      "seed_name": "Garlic Seeds",      "seasons": ["spring"], "growth_days": 4,  "regrows": False, "sell_price": 60,  "buy_price": 40},
    {"name": "Bean",        "seed_name": "Bean Starter",      "seasons": ["spring"], "growth_days": 10, "regrows": True,  "sell_price": 40,  "buy_price": 60},
    {"name": "Kale",        "seed_name": "Kale Seeds",        "seasons": ["spring"], "growth_days": 6,  "regrows": False, "sell_price": 110, "buy_price": 70},
    {"name": "Strawberry",  "seed_name": "Strawberry Seeds",  "seasons": ["spring"], "growth_days": 8,  "regrows": True,  "sell_price": 120, "buy_price": 100},
    # ---- summer ----
    {"name": "Tomato",      "seed_name": "Tomato Seeds",      "seasons": ["summer"], "growth_days": 11, "regrows": True,  "sell_price": 60,  "buy_price": 50},
    {"name": "Blueberry",   "seed_name": "Blueberry Seeds",   "seasons": ["summer"], "growth_days": 13, "regrows": True,  "sell_price": 50,  "buy_price": 80},
    {"name": "Hot Pepper",  "seed_name": "Pepper Seeds",      "seasons": ["summer"], "growth_days": 5,  "regrows": True,  "sell_price": 40,  "buy_price": 40},
    {"name": "Melon",       "seed_name": "Melon Seeds",       "seasons": ["summer"], "growth_days": 12, "regrows": False, "sell_price": 250, "buy_price": 80},
    {"name": "Wheat",       "seed_name": "Wheat Seeds",       "seasons": ["summer", "fall"], "growth_days": 4, "regrows": False, "sell_price": 25,  "buy_price": 10},
    {"name": "Corn",        "seed_name": "Corn Seeds",        "seasons": ["summer", "fall"], "growth_days": 14, "regrows": True, "sell_price": 50,  "buy_price": 150},
    # ---- fall ----
    {"name": "Pumpkin",     "seed_name": "Pumpkin Seeds",     "seasons": ["fall"],   "growth_days": 13, "regrows": False, "sell_price": 320, "buy_price": 100},
    {"name": "Eggplant",    "seed_name": "Eggplant Seeds",    "seasons": ["fall"],   "growth_days": 5,  "regrows": True,  "sell_price": 60,  "buy_price": 20},
    {"name": "Cranberries", "seed_name": "Cranberry Seeds",   "seasons": ["fall"],   "growth_days": 7,  "regrows": True,  "sell_price": 75,  "buy_price": 240},
    {"name": "Yam",         "seed_name": "Yam Seeds",         "seasons": ["fall"],   "growth_days": 10, "regrows": False, "sell_price": 160, "buy_price": 60},
    {"name": "Beet",        "seed_name": "Beet Seeds",        "seasons": ["fall"],   "growth_days": 6,  "regrows": False, "sell_price": 100, "buy_price": 20},
]


def list_crops_for_season(season: str) -> list[dict]:
    s = season.strip().lower()
    return [c for c in CROPS if s in c["seasons"]]


def get_crop(name: str) -> dict | None:
    """Look up by crop name OR by seed name. Case-insensitive."""
    n = name.strip().lower()
    for c in CROPS:
        if c["name"].lower() == n or c["seed_name"].lower() == n:
            return c
    return None
