# Stardew Anima

<p align="center">
  <a href="README.md">English</a> | <a href="README.zh-CN.md">简体中文</a> | <a href="AGENTS.md">AI 开发手册</a>
  | <a href="docs/git-guide.zh-CN.md">Git 操作手册</a>
</p>

<p align="center">
  <strong>让 AI 玩星露谷物语 — 无视觉、无截图、纯意图驱动。</strong>
</p>

<p align="center">
  <a href="https://github.com/Oldcircle/stardew-anima"><img src="https://img.shields.io/badge/MCP-Server-blue?style=for-the-badge&logo=data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjIiPjxwYXRoIGQ9Ik0xMiAyTDIgN2wxMCA1IDEwLTV6Ii8+PHBhdGggZD0iTTIgMTdsMTAgNSAxMC01Ii8+PHBhdGggZD0iTTIgMTJsMTAgNSAxMC01Ii8+PC9zdmc+" alt="MCP Server"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge" alt="MIT License"></a>
</p>

<p align="center">
  一个 Python <a href="https://modelcontextprotocol.io/">MCP 服务器</a>，为 LLM 智能体提供 <strong>30 个语义工具</strong>，在星露谷物语中种地、钓鱼、采集、社交。<br>
  基于 <a href="https://github.com/StarDojo2025/stardojo">StarDojo</a> 构建 · 灵感来自 <a href="https://github.com/piyawat-sourcegems/anima">Anima</a>
</p>

---

## 工作原理

```
Claude / 任意 MCP 客户端
        | MCP 协议 (stdio)
        v
  stardew-anima          30 个语义工具
   Python 服务器          "锄一块 3x4 的地" 而非 "转身; 使用; 走一步; 转身; 使用..."
        | socket
        v
  StarDojo SMAPI Mod      游戏内 C# 插件
        |
        v
  Stardew Valley           原版游戏，无需修改
```

**核心理念：** AI 只说"我要什么"（"锄一块 3x4 的地"），服务器负责"怎么做"（装备锄头、清杂草、逐格行走、逐格锄地）。LLM 永远不碰坐标、背包格子序号或按键操作。

## 亮点

- **[意图级工具](#工具-30)** — `till_area(3,4)` 自动装备、清障、行走、锄地。一次调用 = 一个人类意图。如果 AI 需要调 3 次同类工具才完成"一件事"，说明工具粒度错了。
- **[零视觉](#设计约束)** — 纯文字观察，不用截图，不看像素。`observe()` 返回精炼摘要：`[春 12 · 09:30 · 晴] 体力 245/270 · 金币 ¥850 · ...`
- **[结构化失败](#结构化失败)** — 每个工具返回 `{ok, summary, reason, data}`。部分成功是一等公民：`water_all` 返回 `{watered: 30, partial: true, stopped: "low_stamina"}`，由 AI 决定下一步。
- **[跨地图导航](#工具-30)** — `go_to("Pierre")` 在 35 个地点的邻接图上跑 BFS。AI 只说去哪，不管怎么走。
- **[静态知识库](#工具-30)** — 内置 18 种作物、18 个 NPC、5 种水域的完整知识。`lookup_seasonal_crops()` 直接告诉 AI 当季该种什么。
- **[离线测试](#测试)** — mock 测试套件可独立于游戏运行。21 个工具已在真实游戏中验证通过。

## 工具 (30)

| 类别 | 工具 | 说明 |
|---|---|---|
| **感知** | `observe` `check_farm_state` `check_inventory` | 以结构化文字观察世界 |
| **农场全图** | `get_farm_overview` `get_island_farm_overview` | 查看主农场或姜岛西部的室外全图状态与坐标明细 |
| **移动** | `go_to` `go_to_tile` `face` | 跨地图 BFS 导航 + 局部定位 |
| **背包** | `equip` | 模糊匹配物品名，自动选择栏位 |
| **种田** | `till_area` `water_all` `plant_seeds` `harvest_all` | 4 次调用完成完整种植周期 |
| **清理** | `chop_trees_nearby` `clear_weeds_nearby` `mine_stones_nearby` | 区域清理，自动切换工具 |
| **钓鱼** | `scan_fishing_spots` `fish_one_catch` `fish_at_location` | 找水、抛竿、上钩——小游戏是真的 |
| **社交** | `talk_to` `give_gift` | 自动寻路到 NPC 并交互 |
| **生存** | `eat` `sleep_until_morning` | 吃东西回血、睡觉结束一天 |
| **经济** | `ship` `shop_buy` | 出货、购物 |
| **知识** | `lookup_seasonal_crops` `lookup_crop` `lookup_npc` | 内置游戏百科 |
| **兜底** | `interact_in_direction` `choose_dialog_option` | 底层操作兜底 |

### 设计原则

种田工具是整个设计的核心：

- **`till_area`** — 自动清除目标区域的杂草/石头/树枝（按需切换工具），然后逐格锄地
- **`water_all`** — 扫描范围内所有未浇水的耕地，一次调用浇完整块农田
- **`plant_seeds`** — 播种直到种子用完，自动跳过已播种的格子
- **批量工具不会自动吃东西** — 体力不足就停下来返回 `{partial: true, stopped: "low_stamina"}`，由 _AI_ 决定是吃东西、睡觉还是放弃

### 结构化失败

每个工具返回结构化的结果：

```python
ToolResult(
    ok=False,
    summary="浇了 48 格中的 30 格，中断原因：体力不足",
    reason="low_stamina",       # 机器可读的枚举码
    data={"watered": 30, "remaining": 18, "partial": True}
)
```

AI 读取 `reason` 作为枚举码而非解析字符串，让重试和恢复决策变得简单。

两个农场全图工具通过[农场快照 SMAPI Mod](mods/FarmSnapshot/README.md)读取数据，角色可以留在其他地图。

## 快速开始

### 前置条件

- **Stardew Valley**（Steam）+ **SMAPI** 已安装
- **StarDojo 模组**已加载到 SMAPI（socket 通信的游戏控制层）
- **Python 3.10+** 和 **[uv](https://github.com/astral-sh/uv)**（包管理器）

### 安装

```bash
git clone https://github.com/Oldcircle/stardew-anima.git
cd stardew-anima
uv sync
```

### 启动 MCP 服务器

```bash
uv run python -m stardew_anima.server
```

### Claude Desktop 集成

添加到 `~/Library/Application Support/Claude/claude_desktop_config.json`：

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

打开 Claude Desktop，你会看到 30 个星露谷工具可用。开始新的一天，让 Claude 去种地吧。

### Claude Code 集成

添加到 Claude Code 的 MCP 配置：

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

## 项目结构

```
src/stardew_anima/
├── server/        MCP stdio 入口 — 注册工具、分发调用
├── tools/         30 个语义工具，装饰器自动注册
│   ├── registry.py    @tool 装饰器 + ToolRegistry
│   ├── farming.py     锄地 / 浇水 / 播种 / 收获
│   ├── fishing.py     扫描钓点 / 抛竿 / 上钩
│   ├── movement.py    跨地图 BFS 导航
│   ├── social.py      对话 / 送礼
│   └── ...
├── bridge/        StarDojo 适配层 — 轻量 socket 封装
│   ├── proxy.py       ActionProxy 通信
│   └── map_graph.py   35 个地点的邻接图 + 门入口表
├── obs/           游戏状态 → LLM 友好的文字摘要
├── world/         地块分类器、背包解析器、农场状态聚合
└── data/          静态知识库（18 种作物、18 个 NPC、5 种水域）
```

**在工具模块中定义一个语义工具**

```python
from .registry import tool, get_bridge, ToolResult

@tool(
    name="my_new_tool",
    description="做一些很酷的事",
    parameters={
        "type": "object",
        "properties": {"target": {"type": "string"}},
    },
)
def my_new_tool(args: dict) -> ToolResult:
    bridge = get_bridge()
    # ... 实现逻辑 ...
    return ToolResult(ok=True, summary="搞定！")
```

如果新建了模块，将它加入 `src/stardew_anima/tools/__init__.py` 的导入列表。模块被导入时，装饰器会把工具注册到 MCP 服务使用的注册表。

## 测试

```bash
# 运行离线测试
uv run --locked --extra dev python -m pytest

# Live 测试 — 需要运行中的 Stardew Valley + StarDojo
STARDOJO_PORT=10783 uv run --locked --extra dev python -m pytest -m live tests/live
```

每个工具都有对应的 mock 测试，验证发出的 socket 命令格式正确。Live 测试通过 `@pytest.mark.live` 标记，连接真实游戏运行。

## 设计约束

这些是有意为之的设计决策，不是局限：

| 规则 | 原因 |
|---|---|
| **AI 不生成 NPC 对话** | 对话内容由游戏生成。AI 只决定和谁说话、选哪个选项——永远不写台词。 |
| **无视觉、无截图** | 所有观察都是文字。这迫使工具暴露有意义的状态，而非原始像素。 |
| **意图优先** | 如果 AI 需要调用同一工具 3 次才完成"人类觉得是一件事"的动作，说明工具粒度错了。 |
| **不自动恢复** | 批量工具遇到问题就停下报告，由 AI 决定吃东西、睡觉、重试还是放弃。 |

## 路线图

- [x] **Phase 1** — 最小 MCP 服务器，10 个工具
- [x] **Phase 2** — 真游戏联调 + 调试
- [x] **Phase 2.5** — 意图级工具重设计（22 个工具）
- [x] **Phase 2.6** — 钓鱼系统（28 个工具，126 个测试）
- [ ] **Phase 3** — 智能体决策循环、记忆/印象系统、人格
- [ ] **Phase 4** — WebSocket 前端、多智能体

## 技术栈

| 层 | 技术 |
|---|---|
| 语言 | Python 3.10+ |
| 包管理 | [uv](https://github.com/astral-sh/uv) |
| MCP 框架 | [mcp](https://pypi.org/project/mcp/)（官方 SDK） |
| 游戏接口 | [StarDojo](https://github.com/StarDojo2025/stardojo)（SMAPI 模组 + Python 封装） |
| 测试 | pytest + pytest-asyncio |
| 构建 | hatchling (PEP 517) |

## 许可证

[MIT](LICENSE)
