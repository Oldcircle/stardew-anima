# Stardew Anima — LLM Agent 玩星露谷

> **GitHub**: https://github.com/Oldcircle/stardew-anima (私有仓库)


> 让 LLM 通过纯文字工具自主玩 Stardew Valley。无视觉、无截图、纯语义工具调用。

## 第一性原理

> **AI 出意图，脚本干活。AI 看文字状态，调意图级工具。所有"怎么做"由脚本完成。**

判断标准：如果 AI 需要连调 3 次同类工具才完成一件人类觉得是"一件事"的动作，工具粒度就错了。"种田"应该是 `till_area + plant_seeds + water_all` 三次调用，不是上百次 face/use。

## 项目概述

- **目标**：把 Anima 的 tool-based agent 架构嫁接到真实游戏世界（Stardew Valley）
- **底座**：StarDojo（已克隆在 `~/Opensource/vendor/stardojo`）— 提供 SMAPI mod + Python ActionProxy（socket + mmap），已完成 90% 的脏活
- **复用**：Anima 的 prompt 框架、记忆/印象系统、决策循环、人格 YAML、WebSocket 前端
- **砍掉**：StarDojo 的视觉模块（SAM / object_detect / icon_replacer）、所有截图相关
- **特别约定**：**NPC 对话不由 AI 生成内容**——agent 只决定"和谁说话"，对话内容用游戏自带的；agent 接收对话结果作为观察

## 参考项目

- **复用主源**：`~/Opensource/projects/ai/anima` — tool/agent/memory/印象/反思 全套架构
- **底座**：`~/Opensource/vendor/stardojo` — SMAPI mod + Python wrapper
- **MCP 工具注册模式参考**：`~/Opensource/forks/openclaw`

## 技术栈

- **语言**：Python 3.10+（与 StarDojo wrapper 同语言，零通信成本）
- **包管理**：uv（轻量、快）
- **MCP 框架**：官方 `mcp` Python SDK
- **测试**：pytest + pytest-asyncio
- **存储**（后续）：SQLite（沿用 anima 的 schema 思路）
- **LLM**（后续）：DeepSeek / OpenAI 兼容端点（沿用 anima providers 思路）

## 目录结构

```
stardew-anima/
├── CLAUDE.md / PLAN.md / DESIGN.md / STATUS.md
├── pyproject.toml
├── src/stardew_anima/
│   ├── bridge/        # StarDojo ActionProxy 的封装层（thin wrapper + 错误处理）
│   ├── obs/           # 观察翻译：JSON → LLM 友好的文字摘要
│   ├── tools/         # ★ 语义工具（hoe / water / plant / harvest / go_to / talk_to / ...）
│   ├── server/        # MCP server 入口
│   ├── agent/         # （Phase 2+）anima 风格决策循环
│   ├── memory/        # （Phase 2+）记忆/印象系统
│   └── persona/       # （Phase 2+）人格 YAML 加载
├── tests/             # pytest 单测（Mock socket）+ live 测试（连真游戏）
├── personas/          # 人格 YAML
└── data/              # 工具元描述、地点常识、作物百科
```

## 阶段

- **Phase 1**：✅ 最小 MCP server，10 工具，46 mock 测试
- **Phase 2**：✅ 真游戏 live 联调
- **Phase 2.5**：✅ Tier 1 重设计，22 个意图级工具
- **Phase 2.5+**：✅ cleanup 工具集（chop_trees / clear_weeds / mine_stones），共 25 工具，110 mock 测试
- **Phase 2.6**：✅ 钓鱼（scan_fishing_spots + fish_one_catch + fish_at_location，28 工具，126 mock 测试）— 待 live 验证
- **Phase 3**：anima 风格 agent 主循环 + 记忆/印象 + 人格
- **Phase 4**：WebSocket 前端 + 多 agent

详见 [PLAN.md](./PLAN.md) 和 [STATUS.md](./STATUS.md)。

## 开发命令

```bash
# 安装
uv sync

# 单元测试（Mock，不需要游戏）
uv run pytest

# Live 测试（需要 Stardew + SMAPI + StardojoMod 在跑）
uv run pytest -m live

# 启动 MCP server（stdio）
uv run python -m stardew_anima.server
```

## 测试约定

- **每写一个工具就写一个单测**：Mock `ActionProxy._post_message` 验证发出的 socket 命令格式正确
- **观察翻译器单独测**：构造一份典型 observe JSON，断言摘要文本符合预期
- **live 测试用 `@pytest.mark.live`**：默认 skip，需要 `--run-live` 才执行
- 跑测试是一等公民：写完任何代码先跑 `uv run pytest`，红了不往后走

## 活跃文档

- [PLAN.md](./PLAN.md) — 分期实现计划
- [DESIGN.md](./DESIGN.md) — 架构与关键决策
- [STATUS.md](./STATUS.md) — 当前进度与下次入口

## 关键约定

- **意图级工具**：`till_area(direction, w, h)` 而不是 `face → use → step → face → use ...`。LLM 不接触坐标精算、不接触工具栏数字、不接触菜单序号
- **自动批处理**：`water_all()` 一次浇完所有未浇水的地，`harvest_all()` 一次收完所有成熟作物——AI 不一格一格调
- **自动处理障碍**：要锄的区域里有杂草/石头/树枝？脚本自己 equip 镰刀/镐/斧清掉再锄
- **状态先暴露**：`check_farm_state()` 返回"已开垦 X 格 / 未浇水 Y 格 / 成熟 Z 株"，AI 才能基于聚合状态做意图决策
- **NPC 对话内容不由 AI 生成**：agent 决定"和谁说话/送什么礼物"，对话内容由游戏决定。对话分支选项可以暴露给 AI 让它选序号（仍然不写台词）
- **失败结构化**：`{ok: false, reason: "stamina_too_low", summary: "..."}`，AI 能读懂 enum 并调整
- **批处理工具的中断决策权交给 AI**：`water_all` 体力空了 → 返回 `{watered: 30, partial: true, stopped: 'low_stamina'}`，**不**自动吃饭续命；让 AI 决定吃东西还是回家
- **观察是文字摘要不是 JSON dump**：见 `obs/summarizer.py`
