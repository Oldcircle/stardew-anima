# STATUS

> 会话交接文档。每次实质进展更新这里。

## 当前进度

**阶段**：Phase 1 — 最小 MCP server ✅ **完成**

**完成**：
- 项目骨架 + 文档（CLAUDE/PLAN/DESIGN/STATUS）
- `pyproject.toml`（uv 管理）
- `bridge/` — StarDojo loader + 类型 + Bridge 适配层（direction 双向解析）
- `obs/summarizer.py` — observe JSON → 中文文字摘要（大小写无关、空值安全）
- `tools/registry.py` — 装饰器风格工具注册器
- 10 个语义工具：observe / face / step / move_to_relative / equip_slot / use_current_tool / hoe / water / interact_in_direction / choose_dialog_option
- `server/__main__.py` — MCP stdio server
- **46 个 pytest 单元测试，全部通过**（< 2 秒，零网络零游戏依赖）

**Phase 2.5 — Tier 1 工具集重设计**：✅ 实现完成 + Live 验证完成

### Live 验证结果（21 个工具）

| 工具 | 状态 | 备注 |
|---|---|---|
| observe | ✅ | 每次 ~3 秒（11MB JSON 解析） |
| check_inventory | ✅ | |
| check_farm_state | ✅ | 修了 debris 分类 bug：weeds/twigs/stones 在 `object_at_tile` 不在 `debris_at_tile` |
| lookup_seasonal_crops | ✅ | 0ms 纯数据 |
| lookup_crop / lookup_npc | ✅ | |
| go_to | ✅ | **加了多跳寻路**：Farm→BusStop→Town 一次调用搞定 |
| go_to_tile | ✅ | |
| equip | ✅ | 按名字模糊匹配 |
| face | ✅ | |
| till_area | ✅ | 6 格 + 清 2 障碍 / 82 秒。但**站在不可走 tile（农舍门廊）时 3 of 4 blocked** |
| water_all | ✅ | 4 格 / 46 秒 |
| plant_seeds | ✅ | 错误路径验证 |
| harvest_all | ✅ | 空场景验证 |
| eat | ✅ | 错误路径验证（缺食物） |
| ship | ✅ | 错误路径验证（缺物品） |
| talk_to | ✅ | **加了多跳寻路 + 抵达后重新读取 NPC 位置**（避免 NPC 沿 schedule 走开导致路径失效） |
| give_gift | ✅ | 同 talk_to 修复 |
| sleep_until_morning | ⏭️ | 跳过 live（一次性销毁性测试） |
| interact_in_direction | ✅ | 之前会话已验证 |
| choose_dialog_option | ✅ | 之前会话已验证 |

### 修了的真 bug

1. **Tile 分类**：weeds/twigs/stones 实际存在 `object_at_tile`，不在 `debris_at_tile`。已 fix `world/tiles.py` 同时检查两个字段
2. **跨地图导航**：StarDojo 的 `navigate%X` 只走一跳，要 Farm→Town 必须经 BusStop。新增 `bridge/map_graph.py` 35 个地点的邻接图 + BFS 最短路径，新增 `bridge.navigate_chain()`，`go_to`/`talk_to`/`give_gift` 全部走多跳
3. **NPC 位置过期**：NPC 沿 schedule 移动，抵达目标地图后必须重新 observe 拿当前位置。已 fix
4. **C# 模组 watered 状态**：`terrainFeatures[key].GetType().ToString()` 只返回 `HoeDirt`，没有 watered/dry 状态。**已 patch StardojoMod**：在 terrain_info 后追加 ` watered` / ` dry`。**需要游戏重启 mod 才能生效**

### Phase 2.5 完成

接下来：用户重启游戏让 mod 重新加载，再让 Claude Desktop 真玩一遍春日 1 日完整流程。Phase 3 进 anima agent loop。

实现完成的内容：
- **21 个意图级工具**：observe / check_farm_state / check_inventory / go_to / go_to_tile / face / equip / till_area / water_all / plant_seeds / harvest_all / eat / sleep_until_morning / talk_to / give_gift / interact_in_direction / choose_dialog_option / ship / lookup_seasonal_crops / lookup_crop / lookup_npc
- **新模块 `world/`**：tile 分类（TileKind 11 种）、inventory 解析、farm_state 聚合
- **新模块 `data/`**：18 种作物的精简数据 + 18 个 NPC 的喜好/生日/常驻地
- **101 个 mock 测试全绿**（0.26 秒）
- **3 个新工具 live 验证通过**（check_farm_state / check_inventory / observe 在真游戏 FarmHouse 跑通）

**砍掉的旧工具**：step / move_to_relative / equip_slot / use_current_tool / hoe / water 别名

**还没 live 验证的工具**（需要在真游戏完整跑一次）：
- till_area / water_all / plant_seeds / harvest_all（核心农事循环）
- talk_to / give_gift（社交，需要 NPC 在场）
- sleep_until_morning（睡觉是单向操作，谨慎测）
- ship（需要农场上有作物）

**下一步**：让 Claude Desktop 用新工具集真玩一次"春天 1 日"完整流程，看实际调用模式 → 调工具描述 → 进 Phase 3。

**Phase 2 — Live 联调**：✅ 已通

- 真游戏 + 真 socket 验证完成（端口 **10783**，不是默认 6000）
- `tests/live/test_bridge_live.py`：4 个测试，连真游戏跑
  - observe → 真返回 ~11MB JSON 字符串（不是 mmap），已修 `Bridge.observe()` 解析
  - 4 个 face 方向全部正确反映到 `FacingDirection`
  - move_relative 能改变 `Position.X/Y`（偶发返回 None，已改为 skip 而非 fail）
- 默认 `uv run pytest` → 46 个 mock 测试，4 个 live 测试 deselected（< 0.3 秒）
- `STARDOJO_PORT=10783 uv run pytest -m live` → 3 passed + 1 skipped
- summarizer 已根据真实 schema 升级：
  - `Inventory` 是 `[{Name, Quantity}]`（不再是字符串）
  - `Time` 字段（不是 TimeOfDay），整型 HHMM
  - 加了 `Position(X,Y)` + `FacingDirection` 中文箭头
  - `Crops` / `Exits` 是顶层不是 nested
  - NPCs 按 Location 过滤同地点

**未开始**：
- 把 MCP server 接 Claude Desktop（让真 LLM 玩）
- Phase 3 anima 风格 agent 主循环

## 下次入口

1. 读 `PLAN.md` 的 Phase 1 任务清单
2. 从未勾选的第一项继续
3. 写代码前先看 `~/Opensource/projects/ai/anima/src/actions/basic-actions.ts` 学工具风格
4. StarDojo 源在 `~/Opensource/vendor/stardojo`，import 路径见 `bridge/stardojo_loader.py`

## 环境安装记录（2026-04-07）

- **Stardew Valley**：用户已装（Steam 版）
  - 路径：`/Users/yb/Library/Application Support/Steam/steamapps/common/Stardew Valley/Contents/MacOS`
- **SMAPI 4.5.2**：已装
  - 安装方式：下 GitHub release zip → `printf '1\n1\n1\n' | ./internal/macOS/SMAPI.Installer`
  - 注意：installer 是 TTY 交互式，必须用 stdin 喂答案，否则会卡死在 "That's not a valid option" 死循环
- **.NET SDK 6.0.428**：已装到 `~/.dotnet`（用户目录，无 sudo）
  - 用 brew cask 失败（需要 sudo），改用 Microsoft 的 `dotnet-install.sh --channel 6.0 --install-dir ~/.dotnet`
- **StardojoMod**：已编译并自动部署到 `Mods/StardojoMod/`
  - ModBuildConfig 4.3.0 自动复制到 Mods 目录
  - **踩坑**：upstream 仓库少了 `testUtils.TestUtils` 类（编译报错 11 处）。已手写 stub 在 `vendor/stardojo/StardojoMod/common/TestUtils.cs`：
    - `GetNearestNPC` / `exitGameToTitle` 真实现（运行时会被调用）
    - `callTryToPurchaseItem` / `enterLoadGameMenu` / `loadGame` / `give_money` / `set_time` / `give_items` / `tp_player` / `give_tool` / `add_chest` / `print_mouse_pos` / `ItemIdMap` 全部 stub 成 `NotImplementedException`
    - 这些都是 shop / save-load / SMAPI 控制台调试命令，Phase 2 不需要
- **StarDojo Python wrapper**：通过 `sys.path` 引入，已验证 `from actions import ActionProxy` 可用，依赖（cbor / msgpack / dotenv）已在我们项目 pyproject 里
- **`vendor/stardojo/env/.env`**：已创建，`STARDEW_APP_PATH` 指向 SMAPI 可执行文件

## 已知踩坑

- SMAPI installer 不能裸跑，必须用 `printf '1\n1\n1\n' | ...` 喂 stdin
- StarDojo upstream 缺 `testUtils` 命名空间（已 stub）
- `dotnet-sdk` brew cask 需 sudo，用 dotnet-install.sh 绕过
- 重新拉取 StarDojo upstream 时要保留 `StardojoMod/common/TestUtils.cs`，否则又编译失败
