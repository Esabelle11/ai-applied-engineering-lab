"""Shared result types for live generation, replay, and optional audio."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

from applied_ai.media import AudioTimelineEntry


@dataclass(frozen=True, slots=True)
class ResearchBrief:
    """The reviewed source record; this example intentionally does no web research."""

    title: str
    source: str
    published_at: str
    facts: tuple[str, ...]
    topic: str
    background: str


@dataclass(frozen=True, slots=True)
class DebateTurn:
    speaker: str
    text: str
    phase: str


@dataclass(frozen=True, slots=True)
class AudioArtifact:
    """A local recording and the measured, speaker-level timing metadata."""

    path: Path
    duration_seconds: float
    timeline: tuple[AudioTimelineEntry, ...] = ()


@dataclass(frozen=True, slots=True)
class DebateResult:
    topic: str
    background: str
    research: ResearchBrief
    transcript: tuple[DebateTurn, ...]
    debate_package: Mapping[str, Any]
    provider: str
    model: str
    audio: AudioArtifact | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "debate_package", MappingProxyType(dict(self.debate_package)))

    # These aliases keep the original graph-oriented case-study API usable for
    # callers that only need to know whether the directed discussion finished.
    @property
    def completed(self) -> bool:
        return True

    @property
    def history(self) -> tuple[str, ...]:
        return ("opening", "optimist", "skeptic", "synthesis")

    @property
    def data(self) -> Mapping[str, str]:
        closing = next(
            (turn.text for turn in reversed(self.transcript) if turn.speaker == "Marcus"), ""
        )
        return MappingProxyType({"synthesis": closing})


@dataclass(frozen=True, slots=True)
class TurnInstruction:
    speaker: str
    phase: str
    task: str
