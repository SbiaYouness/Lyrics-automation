from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any


def _source_path(source_config: dict[str, Any], kind: str) -> Path:
    if "path" not in source_config:
        raise ValueError(f"Missing {kind} source path")
    return Path(source_config["path"]).expanduser()


def acquire_local_file(source_config: dict[str, Any], destination: Path, *, kind: str) -> Path:
    source_path = _source_path(source_config, kind)
    if not source_path.is_file():
        raise FileNotFoundError(f"{kind.capitalize()} source not found: {source_path}")

    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source_path, destination)
    return destination


def acquire_audio(source_config: dict[str, Any], destination: Path) -> Path:
    return acquire_local_file(source_config, destination, kind="audio")


def acquire_cover(source_config: dict[str, Any], destination: Path) -> Path:
    return acquire_local_file(source_config, destination, kind="cover")
