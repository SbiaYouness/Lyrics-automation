from __future__ import annotations

import argparse
import json
from pathlib import Path

from .config import load_config
from .pipeline import run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the lyrics automation pipeline.")
    parser.add_argument("--config", required=True, help="Path to a JSON config file")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config_path = Path(args.config)
    config = load_config(config_path)
    context = run_pipeline(config)

    summary = {
        "project_root": str(context.paths.root),
        "artifacts": {key: str(value) for key, value in context.artifacts.items()},
        "metadata": context.data.get("metadata", {}),
        "notes": context.notes,
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
