# Stardew Anima

> Let an LLM play Stardew Valley like a human, through high-level intent tools — no vision required.

## What it is

A Python MCP server that exposes **25 intent-level tools** for Stardew Valley
agents. Built on top of [StarDojo](https://github.com/StarDojo2025/stardojo)'s
SMAPI mod for socket-based game control. Inspired by anima's tool-based
agent architecture.

**Design principle**: AI declares *what* it wants ("till a 3×4 plot in front
of me"), the script handles *how* (auto-equip the hoe, clear weeds and stones,
walk every tile, hoe each one). The LLM never thinks in coordinates,
inventory slot indices, or button presses.

```
You / Claude Desktop
        ↓ MCP protocol
stardew-anima server (Python)
        ↓ semantic tools
Bridge adapter
        ↓ socket
StardojoMod (C# SMAPI plugin)
        ↓
Stardew Valley
```

## Tools (25)

| Category | Tools |
|---|---|
| **Awareness** | `observe`, `check_farm_state`, `check_inventory` |
| **Movement** | `go_to(target)` (multi-hop cross-map), `go_to_tile(x,y)`, `face(direction)` |
| **Inventory** | `equip(item_name)` |
| **Farming** | `till_area(width, height)`, `water_all`, `plant_seeds(seed)`, `harvest_all` |
| **Cleanup** | `chop_trees_nearby`, `clear_weeds_nearby`, `mine_stones_nearby` |
| **Survival** | `eat(item)`, `sleep_until_morning` |
| **Social** | `talk_to(npc)`, `give_gift(npc, item)` |
| **Economy** | `ship(item, qty)`, `shop_buy(item, qty)` |
| **Knowledge** | `lookup_seasonal_crops`, `lookup_crop`, `lookup_npc` |
| **Escape hatches** | `interact_in_direction`, `choose_dialog_option` |

The farming tools are the heart of the design: `till_area` auto-clears weeds /
stones / twigs in the target rect (switching tools as needed), `water_all`
walks every unwatered tilled tile in scan range, `plant_seeds` plants until
seeds run out. AI calls one tool per intent, not one per tile.

The high-level tools are powered by:
- Cross-map BFS over a 35-location adjacency graph
- A door-entry table for buildings (interact-triggered, not warp-triggered)
- A tile classifier (TileKind enum: empty / tilled_dry / tilled_watered /
  crop_growing / crop_mature / debris_weed / debris_stone / ...)

## Install

```bash
# Prereqs: Stardew Valley + SMAPI installed
# Plus the StarDojo mod (we use a patched fork; see docs)

git clone https://github.com/<you>/stardew-anima.git
cd stardew-anima
uv sync
```

Set `STARDOJO_PORT` env var (default 10783) and make sure StarDojo points
at your Stardew install via `vendor/stardojo/env/.env`.

## Run

```bash
# Unit tests (101 mock tests, ~0.3s, no game required)
uv run pytest

# Live tests (requires running game with StardojoMod loaded)
STARDOJO_PORT=10783 uv run pytest -m live

# MCP server (stdio — for Claude Desktop / Cursor / any MCP client)
uv run python -m stardew_anima.server
```

To use with **Claude Desktop**, add to `~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "stardew-anima": {
      "command": "/opt/homebrew/bin/uv",
      "args": [
        "--directory", "/path/to/stardew-anima",
        "run", "python", "-m", "stardew_anima.server"
      ],
      "env": { "STARDOJO_PORT": "10783" }
    }
  }
}
```

## Project layout

```
stardew-anima/
├── CLAUDE.md / PLAN.md / DESIGN.md / STATUS.md   # docs (read first)
├── pyproject.toml
├── src/stardew_anima/
│   ├── bridge/        # StarDojo adapter (socket + map graph + door entries)
│   ├── obs/           # JSON → Chinese text summarizer
│   ├── world/         # tile classifier, inventory parser, farm state
│   ├── data/          # static knowledge (crops, NPCs)
│   ├── tools/         # 22 semantic tools, anima-style registry
│   └── server/        # MCP stdio entry point
└── tests/             # 101 mock tests + live test suite
```

## Status

**Phase 2.5 complete (mostly)** — see [STATUS.md](./STATUS.md) for the live
test report. Remaining issues: shop_buy can navigate to the counter but the
right-click simulation doesn't reliably open Pierre's shop menu (under
investigation). The other 21 tools are verified live.

**Phase 3** (next): port anima's agent loop, memory/impression system,
persona YAML, internal monologue.

## Constraints (the rules)

- **AI does not generate NPC dialogue.** The game produces all speech;
  the agent only chooses *who* to talk to and *which option* to pick.
- **No vision.** All observation is text. Screenshots are intentionally
  ignored even though the mod exposes them.
- **Intent over action.** If the AI needs to call the same tool 3 times
  to do "one thing a human would do", the tool granularity is wrong.

## License

MIT
