from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from .config import validate_config
from .models import PipelineContext
from .processors.cover_cleanup import prepare_cover_cleanup
from .processors.lyrics import write_lyrics_assets
from .processors.metadata import build_metadata, write_metadata
from .project import build_project_paths, ensure_project_structure
from .renderers.canva import build_canva_payload
from .sources.local_files import acquire_audio, acquire_cover
from .uploads.youtube import build_upload_manifest


def _ensure_local_file_source(config: dict[str, Any], key: str) -> dict[str, Any]:
    source_config = config.get(key, {})
    source_type = str(source_config.get("type", "local_file"))
    if source_type != "local_file":
        raise NotImplementedError(
            f"Only local_file {key} sources are implemented in this scaffold. Use a compliant local or licensed source."
        )
    return source_config


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def run_pipeline(config: dict[str, Any]) -> PipelineContext:
    validate_config(config)
    paths = build_project_paths(config)
    ensure_project_structure(paths)
    context = PipelineContext(config=config, paths=paths)

    audio_source = _ensure_local_file_source(config, "audio")
    cover_source = _ensure_local_file_source(config, "cover")

    with ThreadPoolExecutor(max_workers=3) as executor:
        future_audio = executor.submit(acquire_audio, audio_source, paths.audio)
        future_cover = executor.submit(acquire_cover, cover_source, paths.cover)
        future_lyrics = executor.submit(write_lyrics_assets, config["lyrics"], paths.lyrics_txt, paths.lyrics_json)

        context.artifacts["audio"] = future_audio.result()
        context.artifacts["cover"] = future_cover.result()
        lyrics_result = future_lyrics.result()
        context.artifacts["lyrics_txt"] = lyrics_result["lyrics_txt"]
        context.artifacts["lyrics_json"] = lyrics_result["lyrics_json"]
        context.data["lyrics_line_count"] = lyrics_result["line_count"]

    lyrics_payload = _load_json(paths.lyrics_json)
    context.data["lyrics_payload"] = lyrics_payload

    cleanup_request_path = paths.root / "cover" / "cleanup_request.json"
    cleanup_result = prepare_cover_cleanup(config, paths.cover, paths.cleaned_cover, cleanup_request_path)
    context.artifacts["cleaned_cover"] = cleanup_result["cleaned_cover"]
    context.artifacts["cover_cleanup_request"] = cleanup_result["cover_cleanup_request"]
    context.note("Cover cleanup remains browser-assisted or manual. The current scaffold writes a request artifact and keeps the file boundaries stable.")

    metadata = build_metadata(config, lyrics_lines=lyrics_payload.get("lines", []))
    write_metadata(metadata, paths.metadata_json)
    context.artifacts["metadata_json"] = paths.metadata_json
    context.data["metadata"] = metadata

    canva_payload = build_canva_payload(
        config,
        paths.canva_payload_json,
        cleaned_cover=paths.cleaned_cover,
        lyrics_txt=paths.lyrics_txt,
        lyrics_json=paths.lyrics_json,
        metadata=metadata,
    )
    context.artifacts["canva_payload_json"] = paths.canva_payload_json
    context.data["canva_payload"] = canva_payload

    upload_manifest = build_upload_manifest(
        config,
        paths.upload_manifest_json,
        metadata=metadata,
        canva_payload_path=paths.canva_payload_json,
        video_path=None,
    )
    context.artifacts["upload_manifest_json"] = paths.upload_manifest_json
    context.data["upload_manifest"] = upload_manifest

    context.paths.work_notes.write_text(
        "\n".join(
            [
                f"song_title={context.song_title}",
                f"artist={context.artist}",
                f"audio={context.artifacts['audio']}",
                f"cover={context.artifacts['cover']}",
                f"lyrics_txt={context.artifacts['lyrics_txt']}",
                f"lyrics_json={context.artifacts['lyrics_json']}",
                f"cleaned_cover={context.artifacts['cleaned_cover']}",
                f"metadata_json={context.artifacts['metadata_json']}",
                f"canva_payload_json={context.artifacts['canva_payload_json']}",
                f"upload_manifest_json={context.artifacts['upload_manifest_json']}",
                *context.notes,
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    return context
