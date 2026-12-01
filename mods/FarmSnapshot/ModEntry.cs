using System.Text.Json;
using StardewModdingAPI;
using StardewValley;
using StardewValley.TerrainFeatures;

namespace StardewAnima.FarmSnapshot;

internal sealed class ModEntry : Mod
{
    private string snapshotPath = null!;
    private string? lastWriteError;
    private readonly Dictionary<string, string> farmErrors = new();

    public override void Entry(IModHelper helper)
    {
        string? configuredPath = Environment.GetEnvironmentVariable("STARDEW_FARM_SNAPSHOT");
        snapshotPath = Path.GetFullPath(string.IsNullOrWhiteSpace(configuredPath)
            ? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".stardew-anima", "farms.json")
            : configuredPath);

        helper.Events.GameLoop.SaveLoaded += (_, _) => Publish();
        helper.Events.GameLoop.ReturnedToTitle += (_, _) => Publish();
        helper.Events.GameLoop.OneSecondUpdateTicked += (_, _) =>
        {
            if (!Context.IsSplitScreen || Context.ScreenId == 0)
                Publish();
        };
    }

    private void Publish()
    {
        try
        {
            object payload = Context.IsWorldReady
                ? CaptureWorld()
                : new { version = 1, captured_at = Timestamp(), status = "save_not_loaded" };
            // Replacement keeps readers from observing an incomplete JSON document.
            Directory.CreateDirectory(Path.GetDirectoryName(snapshotPath)!);
            string temporaryPath = snapshotPath + ".tmp";
            File.WriteAllText(temporaryPath, JsonSerializer.Serialize(payload));
            File.Move(temporaryPath, snapshotPath, overwrite: true);
            lastWriteError = null;
        }
        catch (Exception ex)
        {
            if (lastWriteError != ex.Message)
                Monitor.Log($"Could not write the farm snapshot: {ex.Message}", LogLevel.Warn);
            lastWriteError = ex.Message;
        }
    }

    private object CaptureWorld()
    {
        var host = Game1.MasterPlayer;
        return new
        {
            version = 1,
            captured_at = Timestamp(),
            status = "ok",
            date = new { year = Game1.year, season = Game1.currentSeason, day = Game1.dayOfMonth, time = Game1.timeOfDay },
            farms = new Dictionary<string, object>
            {
                ["Farm"] = CaptureLocation("Farm", null),
                ["IslandWest"] = host.hasOrWillReceiveMail("Island_Turtle")
                    ? CaptureLocation("IslandWest", host.hasOrWillReceiveMail("Island_UpgradeHouse"))
                    : new { status = "island_locked" },
            },
        };
    }

    private object CaptureLocation(string name, bool? farmhouseRestored)
    {
        try
        {
            var location = Game1.getLocationFromName(name);
            if (location?.Map == null || location.Map.Layers.Count == 0)
                return new { status = "location_unavailable" };

            var soil = new List<object>();
            var terrain = new List<object>();
            foreach (var pair in location.terrainFeatures.Pairs.OrderBy(pair => pair.Key.Y).ThenBy(pair => pair.Key.X))
            {
                int x = (int)pair.Key.X;
                int y = (int)pair.Key.Y;
                if (pair.Value is HoeDirt dirt)
                {
                    var crop = dirt.crop;
                    string? cropId = crop?.indexOfHarvest.Value;
                    soil.Add(new
                    {
                        x, y,
                        watered = dirt.state.Value == HoeDirt.watered,
                        blocked = location.objects.ContainsKey(pair.Key),
                        crop = crop == null ? null : new
                        {
                            id = cropId ?? "",
                            name = string.IsNullOrEmpty(cropId) ? "?" : ItemRegistry.GetDataOrErrorItem("(O)" + cropId).DisplayName,
                            status = crop.dead.Value ? "dead" : dirt.readyForHarvest() ? "ready" : "growing",
                        },
                    });
                }
                else
                {
                    terrain.Add(new { x, y, kind = pair.Value.GetType().Name });
                }
            }

            foreach (var clump in location.resourceClumps.OrderBy(clump => clump.Tile.Y).ThenBy(clump => clump.Tile.X))
                terrain.Add(new { x = (int)clump.Tile.X, y = (int)clump.Tile.Y, kind = "resource_clump", id = clump.parentSheetIndex.Value });

            var firstLayer = location.Map.Layers[0];
            object result = new
            {
                status = "ok",
                map_size = new { width = firstLayer.LayerWidth, height = firstLayer.LayerHeight },
                weather = Weather(location),
                ignores_seasons = location.SeedsIgnoreSeasonsHere(),
                farmhouse_restored = farmhouseRestored,
                soil,
                terrain,
                objects = location.objects.Pairs.OrderBy(pair => pair.Key.Y).ThenBy(pair => pair.Key.X).Select(pair => new
                {
                    x = (int)pair.Key.X, y = (int)pair.Key.Y,
                    id = pair.Value.QualifiedItemId, name = pair.Value.DisplayName,
                    kind = ObjectKind(pair.Value),
                    ready = pair.Value.readyForHarvest.Value,
                }).ToArray(),
                buildings = location.buildings.OrderBy(building => building.tileY.Value).ThenBy(building => building.tileX.Value).Select(building => new
                {
                    x = building.tileX.Value, y = building.tileY.Value,
                    kind = building.buildingType.Value,
                    width = building.tilesWide.Value, height = building.tilesHigh.Value,
                }).ToArray(),
                animals = location.animals.Pairs.OrderBy(pair => pair.Key).Select(pair => new
                {
                    id = pair.Key, name = pair.Value.Name, kind = pair.Value.type.Value,
                    x = (int)pair.Value.Tile.X, y = (int)pair.Value.Tile.Y,
                }).ToArray(),
            };
            farmErrors.Remove(name);
            return result;
        }
        catch (Exception ex)
        {
            if (!farmErrors.TryGetValue(name, out string? previousError) || previousError != ex.Message)
                Monitor.Log($"Could not read {name}: {ex.Message}", LogLevel.Warn);
            farmErrors[name] = ex.Message;
            return new { status = "location_unavailable" };
        }
    }

    private static string Weather(GameLocation location)
    {
        if (location.IsLightningHere()) return "storm";
        if (location.IsGreenRainingHere()) return "green_rain";
        if (location.IsRainingHere()) return "rain";
        if (location.IsSnowingHere()) return "snow";
        if (location.IsDebrisWeatherHere()) return "wind";
        return "clear";
    }

    private static string ObjectKind(StardewValley.Object item)
    {
        if (item.IsSprinkler()) return "sprinkler";
        if (item.IsWeeds()) return "weed";
        if (item.IsBreakableStone()) return "stone";
        if (item.IsTwig()) return "twig";
        return item.GetMachineData() != null ? "machine" : "object";
    }

    private static long Timestamp() => DateTimeOffset.UtcNow.ToUnixTimeSeconds();
}
