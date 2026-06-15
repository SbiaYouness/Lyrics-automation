from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any


def build_cleanup_prompt(config: dict[str, Any]) -> str:
    song_title = str(config.get("song_title", "the song"))
    artist = str(config.get("artist", "the artist"))
    cleanup_config = config.get("cover_cleanup", {})
    return str(
        cleanup_config.get(
            "prompt",
            f"Remove all text from the cover art and simplify it for a lyrics video for {artist} - {song_title}. Keep the image clean, darkened, and readable as a thumbnail-style background.",
        )
    )


def prepare_cover_cleanup(
    config: dict[str, Any],
    source_cover: Path,
    cleaned_cover: Path,
    request_path: Path,
) -> dict[str, Any]:
    if not source_cover.is_file():
        raise FileNotFoundError(f"Cover image not found: {source_cover}")

    cleaned_cover.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source_cover, cleaned_cover)

    request_payload = {
        "mode": config.get("cover_cleanup", {}).get("mode", "request"),
        "prompt": build_cleanup_prompt(config),
        "source_cover": str(source_cover),
        "cleaned_cover": str(cleaned_cover),
        "manual_review_required": True,
    }
    request_path.parent.mkdir(parents=True, exist_ok=True)
    request_path.write_text(json.dumps(request_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    return {
        "cleaned_cover": cleaned_cover,
        "cover_cleanup_request": request_path,
        "cleanup_prompt": request_payload["prompt"],
    }
