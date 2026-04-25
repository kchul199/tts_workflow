from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

TensorLike = Any


@dataclass
class TraceContext:
    trace_id: str
    request_id: str
    span_id: Optional[str] = None
    parent_span_id: Optional[str] = None
    tags: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TextCondition:
    text: str
    language: str = "ko"
    tokens: Optional[TensorLike] = None
    token_mask: Optional[TensorLike] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SpeakerCondition:
    embedding: Optional[TensorLike] = None
    style_embedding: Optional[TensorLike] = None
    prompt_representation: Optional[TensorLike] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SemanticPlan:
    content: TensorLike
    prosody: Optional[TensorLike] = None
    durations: Optional[TensorLike] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SpeechRepresentation:
    values: TensorLike
    sample_rate: int
    frame_rate: float
    representation_type: str
    lengths: Optional[TensorLike] = None
    tokenizer_version: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AudioBatch:
    waveform: TensorLike
    sample_rate: int
    lengths: Optional[TensorLike] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RuntimeProfileConfig:
    name: str
    streaming: bool
    sampler_name: str
    sampler_steps: int
    target_p95_latency_ms: int
    max_context_seconds: float
    chunk_seconds: Optional[float] = None
    overlap_seconds: Optional[float] = None
    enable_cache: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)
