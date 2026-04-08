# Stardew Anima — 架构设计

## 分层

```
┌────────────────────────────────────────────────┐
│ LLM (Claude / DeepSeek / ...)                  │
└─────────────────┬──────────────────────────────┘
                  │ MCP (stdio / sse)
┌─────────────────▼──────────────────────────────┐
│ MCP Server (server/__main__.py)                │
│   工具注册器 + schema + dispatch                │
└─────────────────┬──────────────────────────────┘
                  │
        ┌─────────▼──────────┐
        │ tools/ 语义工具层    │  ← LLM 看到的世界
        │ farming / movement │
        │ social / inventory │
        │ observe            │
        └─────────┬──────────┘
                  │
        ┌─────────▼──────────┐
        │ obs/ 观察翻译       │  ← JSON → 文字摘要
        └─────────┬──────────┘
                  │
        ┌─────────▼──────────┐
        │ bridge/ StarDojo   │  ← thin wrapper, 加错误处理
        │ ActionProxy        │
        └─────────┬──────────┘
                  │ socket + mmap
┌─────────────────▼──────────────────────────────┐
│ StardojoMod (C# SMAPI plugin)                  │
└─────────────────┬──────────────────────────────┘
                  │
              Stardew Valley
```

## 关键决策

### 1. 不 fork StarDojo，import 它

StarDojo 仓库放在 `~/Opensource/vendor/stardojo`。我们通过 `sys.path.append` 把 `vendor/stardojo/env` 加进来，直接 `from actions import ActionProxy`。

**好处**：StarDojo 升级时只需 `git pull`，零迁移成本；我们的代码和 StarDojo 完全解耦。

**坏处**：路径耦合。用一个 `bridge/stardojo_loader.py` 集中管理 sys.path，环境变量 `STARDOJO_ROOT` 可覆盖。

### 2. 工具粒度：语义而非原子

❌ 暴露 `move(x,y)` / `turn(d)` / `use()` 给 LLM
✅ 暴露 `hoe_tile(direction="north")` / `plant_seed(seed_id, count=4)`

工具内部自己组合多个原子命令。例如 `hoe_tile`：
```python
def hoe_tile(direction):
    bridge.equip_tool("Hoe")    # choose_item
    bridge.face(direction)       # turn
    bridge.use()                 # use
    obs = bridge.observe()
    return ToolResult(ok=ok, summary="...", data={...})
```

### 3. 失败结构化

每个工具返回 `ToolResult`：
```python
@dataclass
class ToolResult:
    ok: bool
    summary: str           # 给 LLM 看的人话
    data: dict | None = None
    reason: str | None = None  # 失败原因 enum: stamina_low / wrong_tool / blocked / ...
```

LLM 看到 `ok=False` + `reason="stamina_too_low"` 就知道该睡觉/吃饭，而不是无限重试。

### 4. NPC 对话特殊处理

工具签名：
```python
def talk_to(npc_name: str) -> ToolResult
```
**没有 `message` 参数**——schema 里压根不暴露。

工具内部：
1. 寻路靠近 NPC
2. `interact()` 触发对话
3. 读取游戏返回的对话框内容（StarDojo `CurrentMenuData.Details`）
4. 自动 `choose_option(0)` 推进对话直到结束
5. 对比对话前后 NPC friendship，得出 delta
6. 返回 `summary="你和 Abigail 聊了几句关于矿洞的事，她看起来很开心。好感 +12。"`

LLM 只决定"和谁聊"，不写台词。送礼同理：`give_gift(npc, item_name)`，由游戏判断喜恶并返回反应。

### 5. 观察摘要格式

```
[农场 · 春 12 · 09:30 · 晴]
体力 245/270 · 钱 ¥850 · 装备：锄头
背包：锄×1, 浇壶×1, 萝卜种子×5, 面包×2

视野（5×5）：
  脚下：已锄土
  北 1：萝卜（生长 2/4，已浇水）
  东 3：草地
  西 5：水井

附近 NPC：无
今日已做：醒来 / 走到农场西侧
```

由 `obs/summarizer.py` 从 observe JSON 生成。**LLM 不直接看 JSON**。

### 6. MCP 的角色

Phase 1 的 MCP server 是"工具供应商"。任何 MCP 客户端（Claude Desktop、Cursor、自己写的 agent）都能接进来玩星露谷。这让 Phase 3 的 anima agent 不再是唯一消费者，便于调试和分享。

## 与 Anima 的对应

| Anima | Stardew Anima |
|---|---|
| `actions/basic-actions.ts` (eat/sleep/go_to) | `tools/movement.py` + `tools/farming.py` + ... |
| `actions/types.ts` (`ActionDefinition`) | `tools/registry.py` (`Tool` dataclass) |
| `agent/prompt-builder.ts` 把 ActionDefs 转 LLM tool schema | MCP 自动做了 |
| `agent/observation-reasoning.ts` | `obs/summarizer.py` + Phase 3 reasoning |
| `world/world-state.ts` | StarDojo observe 已经提供，无需自己维护 |
| `core/tick-engine.ts` | Stardew 自己的时间 + 我们的 polling 循环 |

## 测试策略

| 层 | 工具 | 何时跑 | 依赖游戏 |
|---|---|---|---|
| Bridge | `tests/test_bridge.py` mock socket.send | 每次 commit | ❌ |
| Tools | `tests/test_tools_*.py` mock bridge | 每次 commit | ❌ |
| Summarizer | `tests/test_summarizer.py` JSON fixture | 每次 commit | ❌ |
| Server | `tests/test_server.py` MCP smoke test | 每次 commit | ❌ |
| Live | `tests/live/test_*.py` `@pytest.mark.live` | 手动 / Phase 2 | ✅ |
