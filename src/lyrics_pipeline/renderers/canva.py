from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def build_canva_payload(
    config: dict[str, Any],
    output_path: Path,
    *,
    cleaned_cover: Path,
    lyrics_txt: Path,
    lyrics_json: Path,
    metadata: dict[str, Any],
) -> dict[str, Any]:
    canva_config = config.get("canva", {})
    payload = {
        "enabled": bool(canva_config.get("enabled", True)),
        "template_id": canva_config.get("template_id", ""),
        "song_title": config["song_title"],
        "artist": config["artist"],
        "intro_text": {
            "song_title": config["song_title"],
            "artist": config["artist"],
        },
        "style": {
            "darkened_background": True,
            "intro_animation": "fade_up",
            "animated_lyrics": True,
            "duplicate_old_style": canva_config.get("duplicate_old_style", True),
        },
        "assets": {
            "cleaned_cover": str(cleaned_cover),
            "lyrics_txt": str(lyrics_txt),
            "lyrics_json": str(lyrics_json),
        },
        "metadata": metadata,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload
