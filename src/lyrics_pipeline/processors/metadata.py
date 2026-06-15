from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _dedupe_preserve_order(values: list[str]) -> list[str]:
    seen: set[str] = set()
    unique: list[str] = []
    for value in values:
        normalized = value.strip()
        if not normalized:
            continue
        key = normalized.lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(normalized)
    return unique


def _apply_template(template: str, *, song_title: str, artist: str) -> str:
    return template.format(song_title=song_title, artist=artist)


def build_metadata(config: dict[str, Any], lyrics_lines: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    song_title = str(config["song_title"])
    artist = str(config["artist"])
    style = config.get("metadata_style", {})

    title_template = str(style.get("title_template", "{artist} - {song_title} (Lyrics)"))
    description_template = str(style.get("description_template", "Official-style lyrics video for {song_title} by {artist}."))
    tag_seed = [str(item) for item in style.get("tag_seed", [])]

    keyword_pool = [song_title, artist, "lyrics", "official lyrics", "music"]
    if lyrics_lines:
        keyword_pool.extend(line.get("section", "") for line in lyrics_lines)

    tags = _dedupe_preserve_order(tag_seed + keyword_pool)
    return {
        "title": _apply_template(title_template, song_title=song_title, artist=artist),
        "description": _apply_template(description_template, song_title=song_title, artist=artist),
        "tags": tags,
        "artist": artist,
        "song_title": song_title,
        "style": style,
    }


def write_metadata(metadata: dict[str, Any], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
    return output_path
