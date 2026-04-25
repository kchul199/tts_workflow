from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class PlatformTraceContext:
    trace_id: str
    request_id: str
    parent_span_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class RuntimeProfileSpec:
    name: str
    streaming: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ServiceDescriptor:
    service_name: str
    domain: str
    architecture_version: str
    model_version: str
    runtime_profiles: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ArtifactReference:
    uri: str
    media_type: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ServiceResult:
    request_id: str
    trace_id: str
    status: str
    descriptor: ServiceDescriptor
    artifacts: list[ArtifactReference] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
