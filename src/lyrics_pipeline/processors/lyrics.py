from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class LyricLine:
    index: int
    section: str
    text: str


def parse_lyrics_text(lyrics_text: str) -> list[LyricLine]:
    current_section = ""
    lines: list[LyricLine] = []

    for raw_line in lyrics_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            current_section = line[1:-1].strip()
            continue
        lines.append(LyricLine(index=len(lines), section=current_section, text=line))

    return lines


def normalize_lyrics_text(lyrics_text: str) -> str:
    return "\n".join(line.rstrip() for line in lyrics_text.splitlines() if line.strip())


def write_lyrics_assets(lyrics_config: dict[str, Any], txt_path: Path, json_path: Path) -> dict[str, Any]:
    lyrics_text = str(lyrics_config.get("text", "")).strip()
    if not lyrics_text:
        raise ValueError("Lyrics text is empty. Provide manual lyrics text or a scraper output.")

    lines = parse_lyrics_text(lyrics_text)
    txt_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    txt_path.write_text(normalize_lyrics_text(lyrics_text) + "\n", encoding="utf-8")

    payload = {
        "source": lyrics_config.get("source", "manual"),
        "line_count": len(lines),
        "lines": [asdict(line) for line in lines],
    }
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    return {
        "lyrics_txt": txt_path,
        "lyrics_json": json_path,
        "line_count": len(lines),
    }
