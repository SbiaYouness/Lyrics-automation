# Lyrics Automation

A modular Python pipeline for preparing lyrics video assets and metadata.

## What this scaffold does

- Creates a per-song project folder.
- Separates audio acquisition, cover acquisition, cover cleanup, lyrics handling, metadata generation, Canva payload preparation, and upload hooks.
- Runs independent acquisition tasks in parallel when possible.
- Writes the lyrics to a text file inside the song folder.

## What it does not do

This scaffold does not automate downloading copyrighted music from YouTube or third-party conversion sites. Use audio you own, have licensed, or have already acquired through a compliant source.

## Project layout

- `src/lyrics_pipeline/models.py` for shared data models.
- `src/lyrics_pipeline/pipeline.py` for orchestration.
- `src/lyrics_pipeline/sources/` for asset acquisition adapters.
- `src/lyrics_pipeline/processors/` for lyrics, cover, and metadata logic.
- `src/lyrics_pipeline/renderers/` for Canva or future render adapters.
- `src/lyrics_pipeline/uploads/` for YouTube upload hooks.

## Run

```bash
python -m lyrics_pipeline.cli --config examples/sample_song.json
```

## Next step

Replace the placeholder adapters with your actual compliant source integrations and browser automation steps.
