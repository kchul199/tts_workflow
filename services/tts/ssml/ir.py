from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SSMLSpeechSegment:
    text: str
    rate_scale: float = 1.0
    volume_db: float = 0.0
    pitch_scale: float = 1.0
    phoneme_override: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class SSMLBreak:
    duration_ms: int
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class SSMLMark:
    name: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class SSMLAudio:
    src: str
    clip_begin_ms: int | None = None
    clip_end_ms: int | None = None
    volume_db: float = 0.0
    fade_in_ms: int = 0
    fade_out_ms: int = 0
    mix_mode: str = "append"
    mix_overlap_ms: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class SSMLDocument:
    operations: list[SSMLSpeechSegment | SSMLBreak | SSMLMark | SSMLAudio]
    warnings: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
