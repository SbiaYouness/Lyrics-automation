from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def build_upload_manifest(
    config: dict[str, Any],
    output_path: Path,
    *,
    metadata: dict[str, Any],
    canva_payload_path: Path,
    video_path: Path | None = None,
) -> dict[str, Any]:
    upload_config = config.get("upload", {})
    manifest = {
        "enabled": bool(upload_config.get("enabled", False)),
        "privacy": upload_config.get("privacy", "private"),
        "title": metadata.get("title", ""),
        "description": metadata.get("description", ""),
        "tags": metadata.get("tags", []),
        "canva_payload": str(canva_payload_path),
        "video_path": str(video_path) if video_path else "",
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest
