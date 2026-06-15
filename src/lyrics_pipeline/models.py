from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .project import ProjectPaths


@dataclass(slots=True)
class PipelineContext:
    config: dict[str, Any]
    paths: ProjectPaths
    artifacts: dict[str, Path] = field(default_factory=dict)
    data: dict[str, Any] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    @property
    def song_title(self) -> str:
        return str(self.config["song_title"])

    @property
    def artist(self) -> str:
        return str(self.config["artist"])

    def note(self, message: str) -> None:
        self.notes.append(message)
