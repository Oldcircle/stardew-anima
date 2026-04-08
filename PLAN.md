# Stardew Anima — 实现计划

## 设计原则

1. **最大复用**：StarDojo wrapper 直接 import，Anima 的架构思路 1:1 移植，不重造轮子
2. **语义工具**：LLM 看到的是 `hoe_tile` / `water_crop` / `talk_to(npc)`，不是 socket 命令
3. **测试先行**：每个工具写完立刻 mock 测；live 测试单独标记，不阻塞日常开发
4. **AI 不写对话**：NPC 对话内容由游戏决定，agent 只决定行为

---

## Phase 1 — 最小 MCP server（当前）

**目标**：跑通"LLM → MCP → 语义工具 → ActionProxy → (mock)"全链路，pytest 全绿。**不连真游戏**。

### 任务清单

- [x] 项目骨架 + uv pyproject + 文档
- [ ] `bridge/proxy.py`：thin wrapper，封装 StarDojo `ActionProxy`，把 `~/Opensource/vendor/stardojo` 加进 sys.path（不复制代码）
- [ ] `bridge/types.py`：`ToolResult` dataclass —— `{ok, summary, data, reason?}`
- [ ] `obs/summarizer.py`：把 observe JSON 翻译成 LLM 友好的文字摘要
- [ ] `tools/registry.py`：工具注册器（参考 anima `actions/types.ts`）
- [ ] `tools/movement.py`：`go_to(location)`、`face(direction)`
- [ ] `tools/farming.py`：`hoe_tile()`、`water_tile()`、`plant_seed(seed_name)`、`harvest()`
- [ ] `tools/inventory.py`：`equip_tool(name)`
- [ ] `tools/observe.py`：`observe()` —— 返回当前文字摘要
- [ ] `tools/social.py`：`talk_to(npc_name)` —— 接近 + interact，对话内容由游戏；返回 `{npc, lines, friendship_delta}`
- [ ] `server/__main__.py`：MCP stdio server，注册所有工具
- [ ] **测试**：每个工具一个 mock 单测；summarizer 一个 fixture 测；server 启动 smoke 测

### 验收标准

- `uv run pytest` 全绿（≥ 15 个用例）
- `uv run python -m stardew_anima.server` 能启动 stdio MCP server，`tools/list` 返回 ≥ 8 个工具
- 工具 schema 在 MCP Inspector 里可视化、参数描述清晰

### 不在 Phase 1 内（明确排除）

- ❌ agent 主循环、prompt 构建、LLM 调用
- ❌ 记忆、印象、反思
- ❌ 连真游戏跑 live 测试
- ❌ 前端、WebSocket
- ❌ 多 agent

---

## Phase 2 — Live 联调 ✅ 已通

- ✅ Stardew + SMAPI + StardojoMod 装好（StardojoMod 自己编译，stub 了缺失的 testUtils）
- ✅ Bridge 真 socket 通信验证
- ✅ summarizer 按真实 schema 升级
- ✅ MCP server 接 Claude Desktop 通

## Phase 2.6 — Fishing（下次会话）

钓鱼是 Stardew 早期最重要的金钱来源。

### 关键设计

> **核心约定（用户定）**：钓鱼工具**不需要保证成功**。失败是允许的——只要返回明确的成败状态和钓到的东西就行。AI 自己决定要不要换地方、要不要继续。

1. **`fish_one_catch(direction)` 工具**：装备钓竿 → 转向水面 → cast → poll 等 "!" exclamation → hook → 等小游戏结束 → 返回结果
   - 返回 schema：`{ok: bool, fish_caught: str | None, reason: 'caught' | 'escaped' | 'no_bite' | 'no_water'}`
   - **不 patch mod 自动赢** —— LLM 不操作 BobberBar 时鱼大概率会跑（vanilla 行为）。这是预期的，AI 自己选择重试/换地图
   - 可选增强：脚本在小游戏期间发送多次 use 命令"按住"（等同人类按住左键），可能提高成功率
2. **`fish_at_location(max_attempts)` 高层工具**：自动找当前地图的水边瓦片 → 走过去 → 调 `fish_one_catch` 多次 → 累计返回
3. **`data/fish.py` 知识库**：水域 → 鱼种 + 最佳季节/时间，供 AI 决策"该去哪钓"
4. **关键约定**：钓鱼可以在**任何水域**进行，每个水域有不同鱼。脚本应支持自动换水域（连续失败时建议换图，AI 自己 go_to）

详见 STATUS.md 末尾的"下次会话入口"。

## Phase 2.5 — Tier 1 工具集重设计（当前）

**核心**：把"motor primitive"工具全部砍掉，按 anima 风格重设为意图级。

### 目标
让 AI 能在 ~20 个工具内跑通"春天 1 日：起床→种田→进城聊天→送礼→回家睡觉"。

### Tier 1 工具列表（19 个）

**A. 感知（3）**
- [ ] `observe`（保留，输出精简）
- [ ] `check_farm_state` — 农场仪表板：未锄/未浇水/成熟/杂草各多少
- [ ] `check_inventory` — 背包按分类返回

**B. 移动（3，已有）**
- ✅ `go_to(target)` / `go_to_tile(x,y)` / `face(direction)`

**C. 装备（1）**
- [ ] `equip(item_name)` — 替代 equip_slot；按名字找

**D. 农事（4）**
- [ ] `till_area(direction, width, height)` — 自动清障 + 锄
- [ ] `water_all` — 自动巡所有未浇水地，自动补水
- [ ] `plant_seeds(seed_name)` — 自动巡所有空开垦地播种
- [ ] `harvest_all` — 自动巡所有成熟作物收割

**E. 社交（2）**
- [ ] `talk_to(npc_name)` — 自动找人 + 走过去 + 推对话；遇分支选项暴露给 AI
- [ ] `give_gift(npc_name, item_name)` — 自动装备 + 找人 + 给

**F. 生存（2）**
- [ ] `eat(item_name)` — 从背包吃东西
- [ ] `sleep_until_morning` — 走床上睡到第二天

**G. 经济（1）**
- [ ] `ship(item_name, qty?)` — 走集装箱扔货

**H. 知识（2）**
- [ ] `lookup_seasonal_crops(season?)` — 当季作物表
- [ ] `lookup_npc(name)` — 喜爱礼物 + 生日 + 大致 schedule

**I. 兜底（2，保留）**
- ✅ `interact_in_direction` / `choose_dialog_option`

### 删掉
- ❌ `equip_slot` / `face`* / `step` / `move_to_relative` / `use_current_tool` / `hoe` / `water` 这些 motor primitive
- (face 暂时保留作为 escape hatch，但工具描述明确标"99% 用 till/water/talk")

### 设计决策（按"像人一样玩"第一性原理）

1. **`till_area` 用 `direction + width + height`**：人类不想坐标，想"在我面前那块地"
2. **`talk_to` 暴露对话分支选项让 AI 选序号**：人会读选项，AI 也应该
3. **`water_all` 体力不足返回 partial**：人会停下决定吃饭还是收工，AI 也应该
4. **知识库用开源数据 dump**：人有 wiki，AI 也应该

---

## Phase 3 — Anima 风格 Agent

---

## Phase 3 — Anima 风格 Agent

- 移植 anima 的 `agent-loop` / `prompt-builder` / `tool-builder`
- 移植 memory/impression（NPC 印象 + 地点印象）
- 移植 reflection
- 人格 YAML：`和平农场主` / `矿洞狂人` / `社交家`
- 决策粒度：高层 planner（5-15 游戏分钟一次）+ 工具脚本执行

---

## Phase 4 — 前端与多 agent

- WebSocket 实时前端，看 agent 内心独白 + 当前游戏状态摘要
- 多 agent 控制多个存档（StarDojo 支持多实例）
- SQLite 持久化

---

## 风险与缓解

| 风险 | 缓解 |
|---|---|
| StarDojo wrapper 在 macOS Apple Silicon 上 mmap/socket 行为有差异 | Phase 1 全 mock，Phase 2 进真游戏前先单跑 wrapper 自测 |
| requirements.txt 重，torch 等不需要 | Phase 1 不装 StarDojo 的 requirements，只用我们自己的 pyproject；通过 sys.path 引入 wrapper 源码（仅依赖 cbor/msgpack/dotenv） |
| 寻路算法（go_to）StarDojo 自带的可能不够智能 | Phase 2 评估，必要时在 tool 层加 A* 或回退到 move_step 序列 |
| LLM 调对话工具时想自己生成台词 | Tool description 明确说"不要传 message 参数"，schema 里也不开放该参数 |
