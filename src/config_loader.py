from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Config must be a mapping: {path}")
    return data


def load_apps(path: Path | None = None) -> dict[str, Any]:
    return load_yaml(path or (ROOT / "config" / "apps.yaml"))


def load_cell_map(path: Path | None = None) -> dict[str, Any]:
    return load_yaml(path or (ROOT / "config" / "cell_map.yaml"))
