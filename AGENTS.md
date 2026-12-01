# Stardew Anima 的 AI 开发手册

本手册适用于整个仓库。接手任务时，先明确要交付的结果，再读相关模块及其测试。涉及 GitHub 协作时，按下文核对仓库和目标分支。维护者在当前任务中明确的范围优先。目录内的说明可以补充该模块的约定。

## 首次接入 GitHub

在拿到的项目目录运行 `git rev-parse --show-toplevel`。根据结果选择起点。

| 当前状态 | 开工方式 |
| --- | --- |
| 返回本项目的根目录 | 运行 `git status --short --branch` 和 `git remote -v`，核对当前分支、已有改动、拉取与推送地址。保留其他人或其他任务的工作。 |
| 只有源码副本，没有 Git 历史 | 保留原目录。在它的上一级，用 `git clone <团队仓库URL> stardew-anima-dev` 将维护者选定的仓库克隆到新目录。逐项对照两个目录的源码、模组、测试和文档，把需要的本地差异带到新克隆的任务分支。手册与根目录 `.gitignore` 中的 `!/AGENTS.md` 规则一起迁移。 |
| 团队决定使用全新的空仓库 | 从已确认的来源克隆，向获授权的空仓库导入带提交历史的基线，再用单独的 PR 引入本地差异。这样可以追溯继承的版本，也能审阅本地增加的功能。 |

项目 README 记载的来源是 `Oldcircle/stardew-anima`。后续开发以维护者选定的 `OWNER/REPO` 为准。采用 fork 时，通常将可写的 fork 命名为 `origin`、来源仓库命名为 `upstream`。个人 fork 独立开发时，PR 的目标也选自己的 fork。目标尚未确定时，可先完成本地编辑和验证，在首次远端写入前确认仓库归属。[项目说明](README.zh-CN.md)

## 从任务到工作分支

1. **写下验收条件。** 查找相关 GitHub Issue、开放的 PR 和已有实现。小改动可在 PR 中直接说明预期行为。跨模块或多人任务用关联 Issue 记录范围、依赖顺序和可独立验收的步骤。例如，姜岛未解锁时，调用方应能读到 `reason="island_locked"`。
2. **选准基线。** 已有任务分支或 PR 时继续使用它。新任务用 `git remote show <基线远端>` 查看默认分支，或采用任务指定的目标分支。下例适用于已确认基线是 `origin/main` 的新任务，分支名随任务替换。

   ```powershell
   git fetch origin
   git switch --no-track -c feat/farm-overview-filter origin/main
   ```

3. **建立可比较的起点。** 读现有调用者和最近的相关测试，先运行与任务最接近的检查。修复缺陷时，记录能复现问题的最小输入和期望输出。多个 AI 并行时，每项独立改动使用自己的分支和工作目录，可用 `git worktree` 隔离。同一接口的修改在关联 Issue 或 PR 中约定先后。
4. **按验收条件实施。** 一次 PR 解决一个可描述的问题。复用项目已有的工具、解析函数和测试夹具。引入依赖时说明用途，更新 [pyproject.toml](pyproject.toml) 并用 uv 生成对应的 [uv.lock](uv.lock)。

## 根据改动选择入口

| 要改的行为 | 代码入口与职责 |
| --- | --- |
| MCP 客户端列出或调用工具 | 服务端把注册表转换为 MCP 工具，把调用结果序列化为 JSON 文本。标准输出承载 stdio 协议，诊断日志写到标准错误。[服务入口](src/stardew_anima/server/__main__.py) · [工具注册表](src/stardew_anima/tools/registry.py) |
| 农事、钓鱼、社交等玩家意图 | 在对应领域模块编排动作。新能力优先表达玩家想完成的一件事，例如浇完待浇地块。可复用的地块、背包和农场状态计算放在世界模型中。[工具模块](src/stardew_anima/tools/) · [世界模型](src/stardew_anima/world/) |
| StarDojo 动作、观测原始数据或导航 | 在桥接层处理通信、响应解析和地图连接，向工具层提供可替换的 Python 接口。StarDojo 本体是外部依赖。[Bridge](src/stardew_anima/bridge/proxy.py) · [地图图谱](src/stardew_anima/bridge/map_graph.py) · [外部源码加载器](src/stardew_anima/bridge/stardojo_loader.py) |
| 观察文字或静态游戏知识 | 在摘要层将状态转成文字，在数据层维护作物、NPC、鱼类资料。游戏观察使用结构化数据，NPC 台词来自游戏。[观察摘要](src/stardew_anima/obs/summarizer.py) · [知识数据](src/stardew_anima/data/) |
| 主农场或姜岛室外全图 | SMAPI 模组写本地 JSON，Python 读取并校验快照，工具负责汇总和分页。这个入口可以在角色位于其他地图时工作。[写入端](mods/FarmSnapshot/ModEntry.cs) · [读取端](src/stardew_anima/bridge/farm_snapshot.py) · [全图工具](src/stardew_anima/tools/farm_overview.py) |

## 新增工具与演进接口

1. **从调用方式设计。** 写出一个典型输入、预期结果以及调用方需要区分的失败情形。优先在已有领域模块使用 `@tool`，声明唯一的工具名、描述和 JSON Schema。参数的必填项、默认行为、类型和取值范围应与处理函数一致。
2. **打通注册路径。** 装饰器在 Python 导入模块时执行。若新建了工具模块，务必把它加入包的显式导入列表。用 `registry.get("工具名")` 检查可发现性，再从 `registry.call(...)` 测试真实的分发路径。[模块导入列表](src/stardew_anima/tools/__init__.py) · [现有调用测试](tests/test_tools_knowledge.py)
3. **保留机器可读的结果。** 处理函数返回 `ToolResult`。`to_dict()` 总会输出 `ok` 和 `summary`，在有失败原因时输出 `reason`，在有数据时输出 `data`。保留已有工具名、参数语义、字段类型和原因码，新增参数优先设为可选。客户端应能用字段判断下一步。[返回类型](src/stardew_anima/bridge/types.py)
4. **处理已完成的动作。** 例如 `water_all` 遇到低体力时可以返回 `ok=True`、`data.partial=True`、`data.stopped="low_stamina"` 及剩余数量。批量工具应报告进度，把进食、睡觉或继续的决定留给调用方。购买、出货等有副作用的操作在超时后先核对游戏状态，再决定是否重试。[浇水实现](src/stardew_anima/tools/farming.py)
5. **按数据来源扩展。** 例如给全图工具增加一项统计，先检查现有快照能否算出。需要新采集项时，再联动 C# 写入端、Python 读取端和快照样例。保持临时文件写完再替换的方式。涉及格式升级时，说明新旧版本配对、兼容路径与回退办法，并用旧格式样例验证。[快照测试](tests/test_tools_farm_overview.py)

以后加入决策循环、记忆或前端时，通过现有工具接口使用游戏能力。共用的接口约定维护在本文件，模块专属的安装、协议或操作细节放入对应目录的 README 并从这里链接。入口、命令或公开行为变化时，在同一 PR 更新受影响的手册段落和中英文使用说明。

## 运行与验证

以下命令在仓库根目录执行。项目支持 Python 3.10 及以上，pytest 位于名为 `dev` 的可选依赖中。全新开发环境从锁文件同步，依赖变更任务另行更新锁文件。[依赖配置](pyproject.toml) · [uv 锁定与同步](https://docs.astral.sh/uv/concepts/projects/sync/)

```powershell
uv sync --locked --extra dev
uv run --locked --extra dev python -m pytest
```

| 变更范围 | 需要的验证 |
| --- | --- |
| 文档 | 检查更改的相对链接、路径和命令。新手册应能被普通 `git add` 跟踪，通过 `git diff --cached --check` 检查暂存改动。 |
| Python 行为 | 先跑相关测试文件，再跑上面的完整离线套件。使用 `tests/conftest.py` 的 `bridge`、`fake_proxy` 构造状态，按改动覆盖成功、失败和部分完成。修复缺陷时保留能捕获该回归的用例。[测试夹具](tests/conftest.py) |
| 新工具或 MCP 分发 | 从新的 Python 进程导入工具包，确认注册表中出现该工具，测试其参数与序列化输出。服务冒烟测试为 `uv run --locked --extra dev python -m pytest tests/test_server.py`。需要连接客户端时，以 `uv run --locked python -m stardew_anima.server` 启动 stdio 服务。 |
| 农场快照协议或 C# 模组 | 运行 `uv run --locked --extra dev python -m pytest tests/test_tools_farm_overview.py`。改动 C# 时还需 .NET 6 SDK 和游戏、SMAPI 程序集，使用 `dotnet build mods/FarmSnapshot/FarmSnapshot.csproj -c Release`。自定义安装位置用 `GamePath` 和 `SmapiPath` 指定。自定义快照位置时，游戏和 Python 进程的 `STARDEW_FARM_SNAPSHOT` 指向同一绝对路径。[模组安装与构建](mods/FarmSnapshot/README.md) |
| 真实游戏动作或 StarDojo 协议 | 在已加载测试存档的 Stardew Valley、SMAPI 和 StarDojo 环境中运行下方 live 测试。它会移动角色并改变朝向。记录所用环境、实际通过数和跳过原因。[真机测试](tests/live/test_bridge_live.py) |

离线 pytest 默认排除了 `live`。真机测试需要含 `env/actions.py` 的外部 StarDojo 源码。加载器默认查找 `~/Opensource/vendor/stardojo`，其他位置用 `STARDOJO_ROOT` 指定。桥接代码的默认端口是 `6000`，live 测试的默认端口是 `10783`，联调时显式把 `STARDOJO_PORT` 设为模组实际监听端口。以下为 PowerShell 示例，路径和端口按本机配置替换。

```powershell
$env:STARDOJO_ROOT = 'D:\src\stardojo'
$env:STARDOJO_PORT = '10783'
uv run --locked --extra dev python -m pytest -m live tests/live
```

Windows 上若快照测试在创建 pytest 临时目录时遇到 `WinError 5`，可给该次命令追加 `--basetemp` 并指定全新的专用目录。交付时分别记录通过、跳过、未运行和失败的检查。缺少游戏或构建依赖时，写明仍需在哪种环境验证。

## 提交、审查与交接

1. 检查 `git diff` 和 `git status --short`，按路径暂存本次改动，再检查 `git diff --cached` 和 `git diff --cached --check`。本机配置、凭据、游戏存档、快照、`.venv/` 及 `bin/`、`obj/` 等生成物留在本地。
2. 在任务分支按意图提交。交付范围包含 GitHub 时，向已核对的可写远端推送该分支，例如 `git push -u origin HEAD`。在 GitHub 开 PR，核对 **base** 为预期接收变更的仓库与分支，**head** 为本次任务分支。已有相关 Issue 就关联，只有完整解决时才用 `Closes #编号`。[GitHub flow](https://docs.github.com/en/get-started/using-github/github-flow)
3. 处理审查意见及仓库实际启用的 CI 检查。若合并基线有相关变化，或解决冲突引入了新改动，在最终提交上重跑受影响的验证。合并按维护者授权和目标分支规则执行。合并后需要撤回时，从对应提交发起回退 PR，协议变更按本次 PR 记录的兼容步骤处理。

PR 描述或给下一位 AI 的交接记录至少回答以下问题。只要求本地交付时，将同样的信息写在任务回复中。

| 交接项 | 填写内容 |
| --- | --- |
| 要解决什么 | 关联 Issue 或原始需求、可观察的验收条件。 |
| 改了哪里 | 关键文件、设计选择、调用方影响。跨层变更写明版本兼容与回退方式。 |
| 如何复核 | 实际执行的命令和结果、未验证项及原因。 |
| 从哪里接手 | 仓库、分支、提交号和已有的 PR 链接。本地源码副本用文件路径和待迁入的改动标明进度。 |
