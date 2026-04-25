from __future__ import annotations

from typing import Any, Dict, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


RuntimeProfileName = Literal["base", "streaming", "premium", "research"]
OutputFormatName = Literal["wav", "flac", "pcm16"]
InputFormatName = Literal["plain", "ssml"]
ResponseStatus = Literal["queued", "streaming", "completed", "failed"]
TraceEventType = Literal[
    "request_received",
    "frontend_encoded",
    "speaker_encoded",
    "ssml_parsed",
    "ssml_rendered",
    "planner_finished",
    "generation_finished",
    "decode_finished",
    "response_sent",
    "feedback_submitted",
    "error",
]


class TraceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trace_id: Optional[str] = None
    parent_span_id: Optional[str] = None


class TTSInferenceRequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: str
    text: Optional[str] = Field(default=None, min_length=1)
    input_format: InputFormatName = "plain"
    ssml: Optional[str] = Field(default=None, min_length=1)
    language: str = "ko"
    speaker_id: Optional[str] = None
    reference_audio_uri: Optional[str] = None
    style_id: Optional[str] = None
    style_text: Optional[str] = None
    emotion: Optional[str] = None
    output_format: OutputFormatName = "wav"
    runtime_profile: RuntimeProfileName = "base"
    stream: bool = False
    trace: Optional[TraceRequest] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_content(self):
        if self.input_format == "ssml":
            if self.ssml is None and self.text and self.text.lstrip().startswith("<"):
                self.ssml = self.text
            if not self.ssml:
                raise ValueError("ssml input_format requires the ssml field.")
            return self

        if not self.text:
            raise ValueError("plain input_format requires the text field.")
        return self


class TTSInferenceErrorModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    message: str


class TTSInferenceResponseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: str
    status: ResponseStatus
    model_version: str
    architecture_version: str
    runtime_profile: RuntimeProfileName
    sample_rate: int = Field(ge=8000)
    audio_uri: Optional[str] = None
    latency_ms: Optional[int] = Field(default=None, ge=0)
    duration_ms: Optional[int] = Field(default=None, ge=0)
    trace_id: str
    error: Optional[TTSInferenceErrorModel] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class TTSFeedbackRequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trace_id: str
    score: int = Field(ge=1, le=5)
    comment: Optional[str] = None
    preferred_audio_uri: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class TTSTraceEventModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trace_id: str
    request_id: str
    span_id: Optional[str] = None
    parent_span_id: Optional[str] = None
    service_name: str
    domain: Literal["tts"]
    architecture_version: Optional[str] = None
    model_version: Optional[str] = None
    runtime_profile: Optional[RuntimeProfileName] = None
    representation_type: Optional[str] = None
    event_type: TraceEventType
    timestamp: str
    metrics: Dict[str, Any] = Field(default_factory=dict)
    tags: Dict[str, Any] = Field(default_factory=dict)
