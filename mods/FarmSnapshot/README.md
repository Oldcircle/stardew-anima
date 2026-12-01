# 农场快照 Mod

此只读 SMAPI Mod 每秒记录主农场 `Farm` 和姜岛西部 `IslandWest` 的室外状态。加载存档时也会立即写快照。角色可以留在其他地图。

## 安装与使用

1. 安装《星露谷物语》1.6 和 SMAPI 4.x。用预编译包时，将其中的 `FarmSnapshot` 文件夹放到游戏的 `Mods` 目录。
2. 通过 SMAPI 启动游戏，加载单机或主机存档。
3. 在现有 Stardew Anima MCP 服务中调用 `get_farm_overview` 或 `get_island_farm_overview`。两者可以单独使用，无需调用 StarDojo 的移动接口。

游戏与 MCP 服务默认通过同一个本地文件交换数据，路径为用户目录下的 `.stardew-anima/farms.json`。如果设置 `STARDEW_FARM_SNAPSHOT`，两个进程都要使用相同的绝对路径。

默认返回待收作物、待浇水的生长中作物、无物件占用的已开垦空地、作物分组、地形与物件统计、建筑与室外动物数量、地图尺寸和天气。通过 `details` 查询一类坐标明细，支持 `soil`、`objects`、`terrain`、`buildings`、`animals`。例如传入 `{"details":"soil","limit":20}`，随后用返回的 `next_offset` 取下一页。快照会持续更新，跨页读取时可对照 `captured_at`。

姜岛工具读取整个 `IslandWest` 室外地图，包含农耕区以外的室外物件。温室、农舍、鸡舍和畜棚等室内区域没有纳入这一版。姜岛锁定、未载入存档、地点读取失败和快照过期分别返回错误原因。

## 从源码编译

需要 .NET 6 SDK。Windows Steam 默认路径可以直接使用以下命令。自定义安装路径时加 `-p:GamePath="游戏目录"`。如果 SMAPI DLL 单独存放，再加 `-p:SmapiPath="含 StardewModdingAPI.dll 的目录"`。

```powershell
dotnet build mods/FarmSnapshot/FarmSnapshot.csproj -c Release
```

把 `bin/Release/net6.0` 中的 `FarmSnapshot.dll` 和 `manifest.json` 一起放到游戏目录 `Mods/FarmSnapshot`。
