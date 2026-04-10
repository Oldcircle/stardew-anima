# Stardew Anima

<p align="center">
  <strong>Let AI play Stardew Valley — no vision, no screenshots, just intent.</strong><br>
  <strong>让 AI 玩星露谷物语 — 无视觉、无截图、纯意图驱动。</strong>
</p>

<p align="center">
  <a href="https://github.com/Oldcircle/stardew-anima"><img src="https://img.shields.io/badge/MCP-Server-blue?style=for-the-badge&logo=data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjIiPjxwYXRoIGQ9Ik0xMiAyTDIgN2wxMCA1IDEwLTV6Ii8+PHBhdGggZD0iTTIgMTdsMTAgNSAxMC01Ii8+PHBhdGggZD0iTTIgMTJsMTAgNSAxMC01Ii8+PC9zdmc+" alt="MCP Server"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge" alt="MIT License"></a>
</p>

<p align="center">
  A Python <a href="https://modelcontextprotocol.io/">MCP server</a> that gives LLM agents <strong>28 semantic tools</strong> to farm, fish, forage, and socialize in Stardew Valley.<br>
  一个 Python <a href="https://modelcontextprotocol.io/">MCP 服务器</a>，为 LLM 智能体提供 <strong>28 个语义工具</strong>，在星露谷物语中种地、钓鱼、采集、社交。
</p>

<p align="center">
  Built on <a href="https://github.com/StarDojo2025/stardojo">StarDojo</a> · Inspired by <a href="https://github.com/piyawat-sourcegems/anima">Anima</a>
</p>

---

## How It Works / 工作原理

```
Claude / Any MCP Client
        | MCP protocol (stdio)
        v
  stardew-anima          28 semantic tools
   Python server          "till a 3x4 plot" not "face; use; step; face; use..."
        | socket
        v
  StarDojo SMAPI Mod      C# plugin inside the game
        |
        v
  Stardew Valley           the actual game, unmodified
```

**The core idea:** AI declares _what_ it wants ("till a 3x4 plot"), the server handles _how_ (equip hoe, clear weeds, walk tiles, till each one). The LLM never touches coordinates, inventory slots, or button presses.

**核心理念：** AI 只说"我要什么"（"锄一块 3x4 的地"），服务器负责"怎么做"（装备锄头、清杂草、逐格行走、逐格锄地）。LLM 永远不碰坐标、背包格子序号或按键操作。

---

## Highlights / 亮点

- **[Intent-Level Tools / 意图级工具](#tools-28--工具-28)** — `till_area(3,4)` auto-equips, clears obstacles, walks tiles, and tills. One call = one human intention. / 一次调用 = 一个人类意图。自动装备、清障、行走、锄地。
- **[Zero Vision / 零视觉](#constraints--设计约束)** — Pure text observation. No screenshots, no pixels. `observe()` returns a compact summary like `[Spring 12 · 09:30 · Sunny] Stamina 245/270 · Gold ¥850` / 纯文字观察，不用截图。
- **[Structured Failure / 结构化失败](#structured-failure--结构化失败)** — Every tool returns `{ok, summary, reason, data}`. Partial success is first-class: `water_all` returns `{watered: 30, partial: true, stopped: "low_stamina"}` and lets the AI decide. / 每个工具返回结构化结果，部分成功也是一等公民，由 AI 决定下一步。
- **[Cross-Map Navigation / 跨地图导航](#tools-28--工具-28)** — `go_to("Pierre")` runs BFS over a 35-location adjacency graph. The AI says where, not how. / 35 个地点的邻接图 BFS 寻路，AI 只说去哪。
- **[Static Knowledge / 静态知识库](#tools-28--工具-28)** — 18 crops, 18 NPCs, 5 fishing domains baked in. / 内置 18 种作物、18 个 NPC、5 种水域的知识。
- **[126 Tests / 126 个测试](#testing--测试)** — Full mock test suite, <2.5s, zero game dependency. 21 tools verified live. / 完整 mock 测试套件，<2.5 秒，21 个工具通过真游戏验证。

---

## Tools (28) / 工具 (28)

| Category / 类别 | Tools / 工具 | Description / 说明 |
|---|---|---|
| **Awareness / 感知** | `observe` `check_farm_state` `check_inventory` | See the world as structured text / 以结构化文字观察世界 |
| **Movement / 移动** | `go_to` `go_to_tile` `face` | Cross-map BFS navigation / 跨地图 BFS 导航 |
| **Inventory / 背包** | `equip` | Fuzzy-match item by name / 模糊匹配物品名自动装备 |
| **Farming / 种田** | `till_area` `water_all` `plant_seeds` `harvest_all` | Full crop lifecycle in 4 calls / 4 次调用完成完整种植周期 |
| **Cleanup / 清理** | `chop_trees_nearby` `clear_weeds_nearby` `mine_stones_nearby` | Area cleanup with auto-equip / 区域清理，自动切换工具 |
| **Fishing / 钓鱼** | `scan_fishing_spots` `fish_one_catch` `fish_at_location` | Find water, cast, hook / 找水、抛竿、上钩 |
| **Social / 社交** | `talk_to` `give_gift` | Navigate to NPC + interact / 自动寻路到 NPC 并交互 |
| **Survival / 生存** | `eat` `sleep_until_morning` | Stay alive, end the day / 吃东西回血、睡觉结束一天 |
| **Economy / 经济** | `ship` `shop_buy` | Sell produce, buy from shops / 出货、购物 |
| **Knowledge / 知识** | `lookup_seasonal_crops` `lookup_crop` `lookup_npc` | In-memory game wiki / 内置游戏百科 |
| **Escape Hatches / 兜底** | `interact_in_direction` `choose_dialog_option` | Low-level fallbacks / 底层操作兜底 |

### Design Principles / 设计原则

The farming tools are the heart of the design:

种田工具是设计的核心：

- **`till_area`** — Auto-clears weeds/stones/twigs, switches tools as needed, then tills every empty tile / 自动清除杂草/石头/树枝，按需切换工具，再逐格锄地
- **`water_all`** — Walks every unwatered tilled tile in scan range, one call waters the whole farm / 一次调用浇完整块农田
- **`plant_seeds`** — Plants until seeds run out, skips already-planted tiles / 播种直到种子用完，跳过已播种格
- **Batch tools never auto-eat** — If stamina runs low, the tool stops and returns `{partial: true}`. The _AI_ decides whether to eat, sleep, or give up / 批量工具不会自动吃东西续命——体力不足就停下来报告，由 AI 决策

### Structured Failure / 结构化失败

Every tool returns a typed result / 每个工具返回结构化的结果：

```python
ToolResult(
    ok=False,
    summary="Watered 30 of 48 tiles, stopped: low stamina",
    reason="low_stamina",       # machine-readable enum / 机器可读枚举
    data={"watered": 30, "remaining": 18, "partial": True}
)
```

The AI reads `reason` as a code, not a string to parse. This makes retry/recovery decisions trivial.

AI 读取 `reason` 作为枚举码而非字符串解析，让重试和恢复决策变得简单。

---

## Quick Start / 快速开始

### Prerequisites / 前置条件

- **Stardew Valley** (Steam) + **SMAPI** installed / 已安装
- **StarDojo mod** loaded in SMAPI / StarDojo 模组已加载
- **Python 3.10+** and **[uv](https://github.com/astral-sh/uv)**

### Install / 安装

```bash
git clone https://github.com/Oldcircle/stardew-anima.git
cd stardew-anima
uv sync
```

### Run as MCP Server / 启动 MCP 服务器

```bash
uv run python -m stardew_anima.server
```

### Claude Desktop Integration / Claude Desktop 集成

Add to / 添加到 `~/Library/Application Support/Claude/claude_desktop_config.json`:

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

Open Claude Desktop — you'll see 28 Stardew tools available. Start a new day, tell Claude to farm, and watch it go.

打开 Claude Desktop，你会看到 28 个星露谷工具可用。开始新的一天，让 Claude 去种地吧。

### Claude Code Integration / Claude Code 集成

Add to your Claude Code MCP settings / 添加到 Claude Code 的 MCP 配置：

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

---

## Architecture / 项目结构

```
src/stardew_anima/
├── server/        MCP stdio entry point / MCP 入口
├── tools/         28 semantic tools, decorator-based auto-registration / 28 个语义工具，装饰器自动注册
│   ├── registry.py    @tool decorator + ToolRegistry
│   ├── farming.py     till / water / plant / harvest
│   ├── fishing.py     scan / cast / hook
│   ├── movement.py    cross-map BFS navigation / 跨地图 BFS 导航
│   ├── social.py      talk / gift
│   └── ...
├── bridge/        StarDojo adapter / StarDojo 适配层
│   ├── proxy.py       ActionProxy socket communication / socket 通信
│   └── map_graph.py   35-location adjacency graph / 35 地点邻接图
├── obs/           Game state → LLM-friendly text / 游戏状态 → LLM 友好文本
├── world/         Tile classifier, inventory parser / 地块分类器、背包解析
└── data/          Static knowledge: 18 crops, 18 NPCs, 5 fishing domains / 静态知识库
```

**Adding a new tool is one file + one decorator / 新增工具只需一个文件 + 一个装饰器：**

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

The MCP server picks it up automatically — no central wiring needed.

MCP 服务器自动发现，无需手动注册。

---

## Testing / 测试

```bash
# Unit tests — 126 mock tests, ~2.5s, no game required
# 单元测试 — 126 个 mock 测试，约 2.5 秒，无需游戏
uv run pytest

# Live tests — requires running game
# Live 测试 — 需要运行中的游戏
STARDOJO_PORT=10783 uv run pytest -m live
```

Every tool has a corresponding mock test. Live tests run against the actual game with `@pytest.mark.live`.

每个工具都有对应的 mock 测试。Live 测试通过 `@pytest.mark.live` 标记，连接真实游戏运行。

---

## Constraints / 设计约束

These are intentional design decisions, not limitations.

这些是有意为之的设计决策，不是局限。

| Rule / 规则 | Why / 原因 |
|---|---|
| **AI does not generate NPC dialogue** / AI 不生成 NPC 对话 | The game produces all speech. The agent chooses _who_ to talk to and _which option_ to pick. / 对话内容由游戏生成，AI 只决定和谁说话、选哪个选项。 |
| **No vision** / 无视觉 | All observation is text. This forces tools to expose meaningful state, not raw pixels. / 纯文字观察，迫使工具暴露有意义的状态而非原始像素。 |
| **Intent over action** / 意图优先 | If the AI calls the same tool 3x to do "one thing", the tool granularity is wrong. / 如果 AI 需要调用同一工具 3 次才完成"一件事"，说明工具粒度错了。 |
| **No auto-recovery** / 不自动恢复 | Batch tools stop on failure and report. The AI decides what to do next. / 批量工具遇到问题就停下报告，由 AI 决定下一步。 |

---

## Roadmap / 路线图

- [x] **Phase 1** — Minimal MCP server, 10 tools / 最小 MCP 服务器，10 个工具
- [x] **Phase 2** — Live game integration / 真游戏联调
- [x] **Phase 2.5** — Intent-level tool redesign, 22 tools / 意图级工具重设计
- [x] **Phase 2.6** — Fishing system, 28 tools, 126 tests / 钓鱼系统
- [ ] **Phase 3** — Agent decision loop, memory, persona / 智能体决策循环、记忆、人格系统
- [ ] **Phase 4** — WebSocket frontend, multi-agent / WebSocket 前端、多智能体

---

## Tech Stack / 技术栈

| Layer / 层 | Technology / 技术 |
|---|---|
| Language | Python 3.10+ |
| Package Manager | [uv](https://github.com/astral-sh/uv) |
| MCP Framework | [mcp](https://pypi.org/project/mcp/) (official SDK) |
| Game Interface | [StarDojo](https://github.com/StarDojo2025/stardojo) (SMAPI mod + Python wrapper) |
| Testing | pytest + pytest-asyncio |
| Build | hatchling (PEP 517) |

## License

[MIT](LICENSE)
