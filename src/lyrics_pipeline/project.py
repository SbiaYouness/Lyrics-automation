from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


def slugify(value: str) -> str:
    cleaned = [character.lower() if character.isalnum() else "-" for character in value.strip()]
    slug = "".join(cleaned)
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug.strip("-") or "untitled"


@dataclass(slots=True)
class ProjectPaths:
    root: Path
    audio: Path
    cover: Path
    cleaned_cover: Path
    lyrics_txt: Path
    lyrics_json: Path
    metadata_json: Path
    canva_payload_json: Path
    upload_manifest_json: Path
    work_notes: Path


def build_project_paths(config: dict[str, Any]) -> ProjectPaths:
    output_dir = Path(config.get("output_dir", "projects"))
    project_slug = config.get("slug") or slugify(f"{config['artist']} {config['song_title']}")
    root = output_dir / project_slug

    return ProjectPaths(
        root=root,
        audio=root / "audio" / "source.mp3",
        cover=root / "cover" / "source.jpg",
        cleaned_cover=root / "cover" / "cleaned.jpg",
        lyrics_txt=root / "lyrics" / "lyrics.txt",
        lyrics_json=root / "lyrics" / "lyrics.json",
        metadata_json=root / "metadata" / "youtube_metadata.json",
        canva_payload_json=root / "render" / "canva_payload.json",
        upload_manifest_json=root / "upload" / "youtube_upload.json",
        work_notes=root / "notes" / "work_notes.txt",
    )


def ensure_project_structure(paths: ProjectPaths) -> None:
    for path in [
        paths.audio.parent,
        paths.cover.parent,
        paths.cleaned_cover.parent,
        paths.lyrics_txt.parent,
        paths.metadata_json.parent,
        paths.canva_payload_json.parent,
        paths.upload_manifest_json.parent,
        paths.work_notes.parent,
    ]:
        path.mkdir(parents=True, exist_ok=True)
