"""Static knowledge — crops, NPCs, recipes — used by lookup_* tools.

Phase 2.5 ships a hand-rolled minimal seed of the most-played content.
Phase 3 (or whenever needed) can swap this for a full dump from a community
data source like Look Up Anything.
"""

from .crops import CROPS, list_crops_for_season, get_crop
from .npcs import NPCS, get_npc

__all__ = ["CROPS", "list_crops_for_season", "get_crop", "NPCS", "get_npc"]
