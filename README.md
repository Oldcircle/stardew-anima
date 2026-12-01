# Stardew Anima

<p align="center">
  <a href="README.md">English</a> | <a href="README.zh-CN.md">简体中文</a> | <a href="AGENTS.md">AI development guide (中文)</a>
  | <a href="docs/git-guide.zh-CN.md">Git guide (中文)</a>
</p>

<p align="center">
  <strong>Let AI play Stardew Valley — no vision, no screenshots, just intent.</strong>
</p>

<p align="center">
  <a href="https://github.com/Oldcircle/stardew-anima"><img src="https://img.shields.io/badge/MCP-Server-blue?style=for-the-badge&logo=data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjIiPjxwYXRoIGQ9Ik0xMiAyTDIgN2wxMCA1IDEwLTV6Ii8+PHBhdGggZD0iTTIgMTdsMTAgNSAxMC01Ii8+PHBhdGggZD0iTTIgMTJsMTAgNSAxMC01Ii8+PC9zdmc+" alt="MCP Server"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge" alt="MIT License"></a>
</p>

<p align="center">
  A Python <a href="https://modelcontextprotocol.io/">MCP server</a> that gives LLM agents <strong>30 semantic tools</strong> to farm, fish, forage, and socialize in Stardew Valley.<br>
  Built on <a href="https://github.com/StarDojo2025/stardojo">StarDojo</a> · Inspired by <a href="https://github.com/piyawat-sourcegems/anima">Anima</a>
</p>

---

## How It Works

```
Claude / Any MCP Client
        | MCP protocol (stdio)
        v
  stardew-anima          30 semantic tools
   Python server          "till a 3x4 plot" not "face; use; step; face; use..."
        | socket
        v
  StarDojo SMAPI Mod      C# plugin inside the game
        |
        v
  Stardew Valley           the actual game, unmodified
```

**The core idea:** AI declares _what_ it wants ("till a 3x4 plot"), the server handles _how_ (equip hoe, clear weeds, walk tiles, till each one). The LLM never touches coordinates, inventory slots, or button presses.

## Highlights

- **[Intent-Level Tools](#tools-30)** — `till_area(3,4)` auto-equips, clears obstacles, walks tiles, and tills. One call = one human intention. If the AI needs 3 calls to do "one thing", the tool granularity is wrong.
- **[Zero Vision](#constraints)** — Pure text observation. No screenshots, no pixels. `observe()` returns a compact summary like `[Spring 12 · 09:30 · Sunny] Stamina 245/270 · Gold ¥850 · ...`
- **[Structured Failure](#structured-failure)** — Every tool returns `{ok, summary, reason, data}`. Partial success is first-class: `water_all` returns `{watered: 30, partial: true, stopped: "low_stamina"}` and lets the AI decide what to do next.
- **[Cross-Map Navigation](#tools-30)** — `go_to("Pierre")` runs BFS over a 35-location adjacency graph with door entries. The AI says where, not how.
- **[Static Knowledge](#tools-30)** — 18 crops, 18 NPCs, 5 fishing domains baked in. `lookup_seasonal_crops()` tells the AI what to plant without wiki-crawling.
- **[Offline tests](#testing)** — The mock suite runs independently of the game. 21 tools verified live in a real Stardew Valley session.

## Tools (30)

| Category | Tools | What They Do |
|---|---|---|
| **Awareness** | `observe` `check_farm_state` `check_inventory` | See the world as structured text |
| **Farm overview** | `get_farm_overview` `get_island_farm_overview` | Read the full outdoor main farm or Ginger Island West |
| **Movement** | `go_to` `go_to_tile` `face` | Cross-map BFS navigation + local positioning |
| **Inventory** | `equip` | Fuzzy-match item by name, auto-select slot |
| **Farming** | `till_area` `water_all` `plant_seeds` `harvest_all` | Full crop lifecycle in 4 calls |
| **Cleanup** | `chop_trees_nearby` `clear_weeds_nearby` `mine_stones_nearby` | Area cleanup with auto-equip |
| **Fishing** | `scan_fishing_spots` `fish_one_catch` `fish_at_location` | Find water, cast, hook — minigame is real |
| **Social** | `talk_to` `give_gift` | Navigate to NPC + interact |
| **Survival** | `eat` `sleep_until_morning` | Stay alive, end the day |
| **Economy** | `ship` `shop_buy` | Sell produce, buy from shops |
| **Knowledge** | `lookup_seasonal_crops` `lookup_crop` `lookup_npc` | In-memory game wiki |
| **Escape Hatches** | `interact_in_direction` `choose_dialog_option` | Low-level fallbacks when needed |

### Design Principles

The farming tools are the heart of the design:

- **`till_area`** auto-clears weeds/stones/twigs in the target rectangle (switching tools as needed), then tills every empty tile
- **`water_all`** walks every unwatered tilled tile in scan range — one call waters the whole farm
- **`plant_seeds`** plants until seeds run out, skipping already-planted tiles
- **Batch tools never auto-eat** — if stamina runs low, the tool stops and returns `{partial: true, stopped: "low_stamina"}`. The _AI_ decides whether to eat, sleep, or give up

### Structured Failure

Every tool returns a typed result:

```python
ToolResult(
    ok=False,
    summary="Watered 30 of 48 tiles, stopped: low stamina",
    reason="low_stamina",       # machine-readable enum
    data={"watered": 30, "remaining": 18, "partial": True}
)
```

The AI reads `reason` as a code, not a string to parse. This makes retry/recovery decisions trivial.

The two farm overview tools use the [Farm Snapshot SMAPI mod](mods/FarmSnapshot/README.md). They can query either outdoor map while the player is elsewhere.

## Quick Start

### Prerequisites

- **Stardew Valley** (Steam) + **SMAPI** installed
- **StarDojo mod** loaded in SMAPI (socket-based game control)
- **Python 3.10+** and **[uv](https://github.com/astral-sh/uv)** (package manager)

### Install

```bash
git clone https://github.com/Oldcircle/stardew-anima.git
cd stardew-anima
uv sync
```

### Run as MCP Server

```bash
uv run python -m stardew_anima.server
```

### Claude Desktop Integration

Add to `~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "stardew-anima": {
      "command": "uv",
      "args": [
        "--directory", "/path/to/stardew-anima",
        "run", "python", "-m", "stardew_anima.server"
      ],
      "env": { "STARDOJO_PORT": "10783" }
    }
  }
}
```

Open Claude Desktop — you'll see 30 Stardew tools available. Start a new day, tell Claude to farm, and watch it go.

### Claude Code Integration

Add to your Claude Code MCP settings:

```json
{
  "mcpServers": {
    "stardew-anima": {
      "command": "uv",
      "args": [
        "--directory", "/path/to/stardew-anima",
        "run", "python", "-m", "stardew_anima.server"
      ],
      "env": { "STARDOJO_PORT": "10783" }
    }
  }
}
```

## Architecture

```
src/stardew_anima/
├── server/        MCP stdio entry point — lists tools, dispatches calls
├── tools/         30 semantic tools with decorator-based auto-registration
│   ├── registry.py    @tool decorator + ToolRegistry
│   ├── farming.py     till / water / plant / harvest
│   ├── fishing.py     scan / cast / hook
│   ├── movement.py    cross-map BFS navigation
│   ├── social.py      talk / gift
│   └── ...
├── bridge/        StarDojo adapter — thin socket wrapper
│   ├── proxy.py       ActionProxy communication
│   └── map_graph.py   35-location adjacency graph + door entries
├── obs/           JSON → text summarizer (game state → LLM-friendly text)
├── world/         Tile classifier, inventory parser, farm state aggregator
└── data/          Static knowledge (18 crops, 18 NPCs, 5 fishing domains)
```

**Define a semantic tool in a tool module**

```python
from .registry import tool, get_bridge, ToolResult

@tool(
    name="my_new_tool",
    description="Does something cool",
    parameters={
        "type": "object",
        "properties": {"target": {"type": "string"}},
    },
)
def my_new_tool(args: dict) -> ToolResult:
    bridge = get_bridge()
    # ... do the thing ...
    return ToolResult(ok=True, summary="Done!")
```

If you create a module, add it to the imports in `src/stardew_anima/tools/__init__.py`. Importing the module registers its decorated tools with the MCP server's registry.

## Testing

```bash
# Run the offline test suite
uv run --locked --extra dev python -m pytest

# Live tests — requires running game with StarDojo
STARDOJO_PORT=10783 uv run --locked --extra dev python -m pytest -m live tests/live
```

Every tool has a corresponding mock test that verifies the socket commands it emits. Live tests run against the actual game with `@pytest.mark.live`.

## Constraints

These are intentional design decisions, not limitations:

| Rule | Why |
|---|---|
| **AI does not generate NPC dialogue** | The game produces all speech. The agent chooses _who_ to talk to and _which option_ to pick — it never writes lines. |
| **No vision, no screenshots** | All observation is text. This forces the tools to expose meaningful state, not raw pixels. |
| **Intent over action** | If the AI calls the same tool 3 times to do "one thing a human would do", the tool granularity is wrong. |
| **No auto-recovery** | Batch tools stop on failure and report. The AI decides whether to eat, sleep, retry, or give up. |

## Roadmap

- [x] **Phase 1** — Minimal MCP server, 10 tools
- [x] **Phase 2** — Live game integration + debugging
- [x] **Phase 2.5** — Intent-level tool redesign (22 tools)
- [x] **Phase 2.6** — Fishing system (28 tools, 126 tests)
- [ ] **Phase 3** — Agent decision loop, memory/impression system, persona
- [ ] **Phase 4** — WebSocket frontend, multi-agent support

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.10+ |
| Package Manager | [uv](https://github.com/astral-sh/uv) |
| MCP Framework | [mcp](https://pypi.org/project/mcp/) (official SDK) |
| Game Interface | [StarDojo](https://github.com/StarDojo2025/stardojo) (SMAPI mod + Python wrapper) |
| Testing | pytest + pytest-asyncio |
| Build | hatchling (PEP 517) |

## License

[MIT](LICENSE)
