"""Read the local snapshot produced by the companion SMAPI mod."""

import json
import os
import time
from pathlib import Path
from typing import Any


class SnapshotError(ValueError):
    def __init__(self, reason: str, message: str):
        super().__init__(message)
        self.reason = reason


def read_farm_snapshot() -> dict[str, Any]:
    default = Path.home() / ".stardew-anima" / "farms.json"
    path = Path(os.environ.get("STARDEW_FARM_SNAPSHOT") or default).expanduser()
    try:
        snapshot = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SnapshotError("snapshot_missing", "找不到农场快照，请通过 SMAPI 加载农场快照 Mod 和存档") from exc
    except OSError as exc:
        raise SnapshotError("snapshot_unreadable", "暂时无法读取农场快照") from exc
    except (UnicodeError, ValueError) as exc:
        raise SnapshotError("snapshot_invalid", "农场快照无法解析") from exc

    if (not isinstance(snapshot, dict) or snapshot.get("version") != 1
            or type(snapshot.get("captured_at")) is not int):
        raise SnapshotError("snapshot_invalid", "农场快照格式或版本不受支持")
    if abs(time.time() - snapshot["captured_at"]) > 30:
        raise SnapshotError("snapshot_stale", "农场快照已过期，请确认游戏及农场快照 Mod 正在运行")
    return snapshot
