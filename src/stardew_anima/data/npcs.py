"""Minimal NPC data — birthdays + loved gifts + rough schedule.

Source: Stardew Valley Wiki public knowledge. Coverage: marriageable +
common town NPCs. Schedules are simplified to typical daytime locations
since the real game varies by season/weather/festivals.
"""

from __future__ import annotations

NPCS: list[dict] = [
    # Bachelorettes
    {
        "name": "Abigail",
        "birthday": "fall 13",
        "loves": ["Amethyst", "Banana Pudding", "Blackberry Cobbler", "Chocolate Cake", "Pufferfish", "Pumpkin", "Spicy Eel"],
        "hates": ["Clay", "Holly"],
        "typical_location": "Pierre's General Store / Mountain (mining)",
        "marriageable": True,
    },
    {
        "name": "Emily",
        "birthday": "spring 27",
        "loves": ["Amethyst", "Aquamarine", "Cloth", "Diamond", "Emerald", "Jade", "Ruby", "Survival Burger", "Topaz", "Wool"],
        "hates": ["Fish"],
        "typical_location": "Stardrop Saloon (evenings) / Emily's house",
        "marriageable": True,
    },
    {
        "name": "Haley",
        "birthday": "spring 14",
        "loves": ["Coconut", "Fruit Salad", "Pink Cake", "Sunflower"],
        "hates": ["Quartz"],
        "typical_location": "Town / Beach",
        "marriageable": True,
    },
    {
        "name": "Leah",
        "birthday": "winter 23",
        "loves": ["Goat Cheese", "Poppyseed Muffin", "Salad", "Stir Fry", "Truffle", "Vegetable Medley", "Wine"],
        "hates": ["Bread", "Fried Egg", "Hashbrowns"],
        "typical_location": "Cindersap Forest cottage",
        "marriageable": True,
    },
    {
        "name": "Maru",
        "birthday": "summer 10",
        "loves": ["Battery Pack", "Cauliflower", "Cheese Cauliflower", "Diamond", "Gold Bar", "Iridium Bar", "Miner's Treat", "Pepper Poppers", "Radioactive Bar", "Rhubarb Pie", "Strawberry"],
        "hates": ["Clay", "Field Snack"],
        "typical_location": "Carpenter's Shop / Hospital (Tuesday/Thursday)",
        "marriageable": True,
    },
    {
        "name": "Penny",
        "birthday": "fall 2",
        "loves": ["Diamond", "Emerald", "Melon", "Poppy", "Poppyseed Muffin", "Red Plate", "Roots Platter", "Sand Dollar", "Tom Kha Soup"],
        "hates": ["Holly", "Quartz"],
        "typical_location": "Trailer / library / teaching at school",
        "marriageable": True,
    },
    # Bachelors
    {
        "name": "Sebastian",
        "birthday": "winter 10",
        "loves": ["Frozen Tear", "Obsidian", "Pumpkin Soup", "Sashimi", "Void Egg"],
        "hates": ["Clay", "Complete Breakfast", "Holly"],
        "typical_location": "Carpenter's Shop basement / Stardrop Saloon (Friday nights)",
        "marriageable": True,
    },
    {
        "name": "Sam",
        "birthday": "summer 17",
        "loves": ["Cactus Fruit", "Maple Bar", "Pizza", "Tigerseye"],
        "hates": ["Holly", "Quartz"],
        "typical_location": "Sam's house / Stardrop Saloon",
        "marriageable": True,
    },
    {
        "name": "Alex",
        "birthday": "summer 13",
        "loves": ["Complete Breakfast", "Salmon Dinner"],
        "hates": ["Holly", "Quartz"],
        "typical_location": "Town (gridball / running) / Alex's house",
        "marriageable": True,
    },
    {
        "name": "Elliott",
        "birthday": "fall 5",
        "loves": ["Crab Cakes", "Duck Feather", "Lobster", "Pomegranate", "Squid Ink", "Tom Kha Soup"],
        "hates": ["Holly", "Snail"],
        "typical_location": "Beach cabin",
        "marriageable": True,
    },
    {
        "name": "Harvey",
        "birthday": "winter 14",
        "loves": ["Coffee", "Pickles", "Super Meal", "Truffle Oil", "Wine"],
        "hates": ["Holly", "Quartz"],
        "typical_location": "Hospital",
        "marriageable": True,
    },
    {
        "name": "Shane",
        "birthday": "spring 20",
        "loves": ["Beer", "Hot Pepper", "Pepper Poppers", "Pizza"],
        "hates": ["Holly", "Quartz"],
        "typical_location": "Marnie's Ranch (chicken coop) / Stardrop Saloon",
        "marriageable": True,
    },
    # Common villagers
    {
        "name": "Pierre",
        "birthday": "spring 26",
        "loves": ["Fried Calamari"],
        "hates": ["Holly"],
        "typical_location": "Pierre's General Store (Mon-Sat 9-5)",
        "marriageable": False,
    },
    {
        "name": "Robin",
        "birthday": "fall 21",
        "loves": ["Goat Cheese", "Peach", "Spaghetti"],
        "hates": ["Holly", "Quartz"],
        "typical_location": "Carpenter's Shop (Mon-Sat 9-5, Tue closed)",
        "marriageable": False,
    },
    {
        "name": "Lewis",
        "birthday": "spring 7",
        "loves": ["Autumn's Bounty", "Glazed Yams", "Hot Pepper", "Vegetable Medley"],
        "hates": ["Holly", "Quartz"],
        "typical_location": "Town Hall / Manor",
        "marriageable": False,
    },
    {
        "name": "Marnie",
        "birthday": "fall 18",
        "loves": ["Diamond", "Farmer's Lunch", "Pink Cake", "Pumpkin Pie"],
        "hates": ["Holly", "Quartz"],
        "typical_location": "Marnie's Ranch (Wed/Sun closed)",
        "marriageable": False,
    },
    {
        "name": "Linus",
        "birthday": "winter 3",
        "loves": ["Blueberry Tart", "Cactus Fruit", "Coconut", "Dish O' The Sea", "Wild Plum", "Yam"],
        "hates": ["Holly", "Quartz"],
        "typical_location": "Mountain tent",
        "marriageable": False,
    },
    {
        "name": "Willy",
        "birthday": "summer 24",
        "loves": ["Catfish", "Diamond", "Iridium Bar", "Mead", "Octopus", "Pumpkin", "Sea Cucumber", "Sturgeon"],
        "hates": ["Holly", "Quartz"],
        "typical_location": "Beach (Fish Shop, Tue closed)",
        "marriageable": False,
    },
]


def get_npc(name: str) -> dict | None:
    n = name.strip().lower()
    for npc in NPCS:
        if npc["name"].lower() == n:
            return npc
    return None
