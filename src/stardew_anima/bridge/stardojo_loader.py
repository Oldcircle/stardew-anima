"""Locate the StarDojo source tree and add it to sys.path.

We deliberately do NOT vendor StarDojo. Instead we point at the cloned repo,
so `git pull` upstream is friction-free. Override with env var ``STARDOJO_ROOT``.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

DEFAULT_STARDOJO_ROOT = Path.home() / "Opensource" / "vendor" / "stardojo"


def stardojo_root() -> Path:
    raw = os.environ.get("STARDOJO_ROOT")
    return Path(raw).expanduser() if raw else DEFAULT_STARDOJO_ROOT


def ensure_on_path() -> Path:
    """Insert the StarDojo `env` dir into sys.path. Returns the root."""
    root = stardojo_root()
    env_dir = root / "env"
    if not env_dir.is_dir():
        raise FileNotFoundError(
            f"StarDojo env dir not found at {env_dir}. "
            f"Set STARDOJO_ROOT or clone https://github.com/StarDojo2025/stardojo.git "
            f"to {DEFAULT_STARDOJO_ROOT}."
        )
    p = str(env_dir)
    if p not in sys.path:
        sys.path.insert(0, p)
    return root
