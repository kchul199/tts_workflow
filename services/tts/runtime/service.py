from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional
from uuid import uuid4

import jsonschema

from services.tts.ssml import (
    SSMLAudio,
    SSMLBreak,
    SSMLMark,
    SSMLParseError,
    SSMLSpeechSegment,
    load_phoneme_lexicon,
    parse_ssml_document,
    render_ssml_document,
    resolve_phoneme_override,
)
from services.tts.runtime.api_models import TTSInferenceResponseModel, TTSTraceEventModel
from services.tts.types import AudioBatch, TraceContext
from src.infer import KoreanTTSInfer
from src.tts_stack import audio_batch_to_bytes, audio_batch_to_pcm16_bytes, save_audio_batch


class TTSServiceError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        request_id: Optional[str] = None,
        trace_id: Optional[str] = None,
        runtime_profile: str = "base",
    ):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.request_id = request_id
        self.trace_id = trace_id
        self.runtime_profile = runtime_profile


class TTSRuntimeService:
    def __init__(
        self,
        model_path: Optional[str] = None,
        device: Optional[str] = None,
        config: Optional[Any] = None,
        architecture_version: str = "v1.0.0",
        model_version: str = "latest_model",
        trace_dir: Optional[str] = None,
        ssml_asset_base_dir: Optional[str] = None,
        ssml_phoneme_lexicon_path: Optional[str] = None,
        persist_traces: bool = True,
        validate_payloads: bool = True,
    ):
        self.architecture_version = architecture_version
        self.model_version = model_version
        self.persist_traces = persist_traces
        self.validate_payloads = validate_payloads
        self.repo_root = Path(__file__).resolve().parents[3]
        self.trace_dir = Path(trace_dir) if trace_dir else self.repo_root / "runs" / "traces" / "tts"
        self.trace_dir.mkdir(parents=True, exist_ok=True)
        if ssml_asset_base_dir:
            raw_asset_base_dir = Path(ssml_asset_base_dir).expanduser()
            if not raw_asset_base_dir.is_absolute():
                raw_asset_base_dir = self.repo_root / raw_asset_base_dir
            self.ssml_asset_base_dir = raw_asset_base_dir.resolve()
        else:
            self.ssml_asset_base_dir = self.repo_root.resolve()
        if ssml_phoneme_lexicon_path:
            raw_lexicon_path = Path(ssml_phoneme_lexicon_path).expanduser()
            if not raw_lexicon_path.is_absolute():
                raw_lexicon_path = self.repo_root / raw_lexicon_path
            self.ssml_phoneme_lexicon_path = raw_lexicon_path.resolve()
        else:
            self.ssml_phoneme_lexicon_path = None
        self.ssml_phoneme_lexicon = load_phoneme_lexicon(self.ssml_phoneme_lexicon_path)
        self.trace_retention_days = 7
        self.schemas = self._load_schemas()
        self.infer = KoreanTTSInfer(model_path=model_path, device=device, config=config)

    def _load_schemas(self) -> Dict[str, Dict[str, Any]]:
        schema_dir = self.repo_root / "schemas"
        return {
            "response": json.loads(
                (schema_dir / "tts_inference_response.schema.json").read_text(encoding="utf-8")
            ),
            "trace": json.loads(
                (schema_dir / "tts_trace_event.schema.json").read_text(encoding="utf-8")
            ),
            "feedback": json.loads(
                (schema_dir / "tts_feedback_event.schema.json").read_text(encoding="utf-8")
            ),
        }

    def _validate_response_payload(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        if not getattr(self, "validate_payloads", False):
            return payload
        TTSInferenceResponseModel.model_validate(payload)
        jsonschema.Draft202012Validator(self.schemas["response"]).validate(payload)
        return payload

    def _validate_trace_payload(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        if not getattr(self, "validate_payloads", False):
            return payload
        TTSTraceEventModel.model_validate(payload)
        jsonschema.Draft202012Validator(self.schemas["trace"]).validate(payload)
        return payload

    def _validate_feedback_payload(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        if not getattr(self, "validate_payloads", False):
            return payload
        jsonschema.Draft202012Validator(self.schemas["feedback"]).validate(payload)
        return payload

    def _build_trace(
        self,
        request_id: str,
        trace_id: Optional[str] = None,
        parent_span_id: Optional[str] = None,
    ) -> TraceContext:
        return TraceContext(
            trace_id=trace_id or str(uuid4()),
            request_id=request_id,
            span_id=str(uuid4()),
            parent_span_id=parent_span_id,
        )

    def _trace_path(self, trace_id: str) -> Path:
        trace_dir = getattr(self, "trace_dir", Path("runs/traces/tts"))
        trace_dir = Path(trace_dir)
        trace_dir.mkdir(parents=True, exist_ok=True)
        return trace_dir / f"{trace_id}.jsonl"

    def _persist_trace_event(self, event: Dict[str, Any]) -> Optional[str]:
        if not getattr(self, "persist_traces", False):
            return None
        trace_path = self._trace_path(event["trace_id"])
        with trace_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False) + "\n")
        return str(trace_path)

    def load_trace_events(self, trace_id: str) -> list[Dict[str, Any]]:
        trace_path = self._trace_path(trace_id)
        if not trace_path.exists():
            raise TTSServiceError(
                code="trace_not_found",
                message=f"Trace was not found: {trace_id}",
                status_code=404,
                request_id=trace_id,
                trace_id=trace_id,
            )
        events = []
        for line in trace_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            events.append(json.loads(line))
        return events

    def _trace_summary_from_events(self, trace_id: str, trace_path: Path, events: list[Dict[str, Any]]) -> Dict[str, Any]:
        last_event = events[-1] if events else None
        error_count = sum(1 for event in events if event.get("event_type") == "error")
        return {
            "trace_id": trace_id,
            "trace_path": str(trace_path),
            "event_count": len(events),
            "last_event_type": last_event["event_type"] if last_event else None,
            "runtime_profile": last_event.get("runtime_profile") if last_event else None,
            "request_id": last_event.get("request_id") if last_event else None,
            "error_count": error_count,
            "updated_at": last_event.get("timestamp") if last_event else None,
            "events": events,
        }

    def _iter_trace_paths(self) -> list[Path]:
        trace_dir = getattr(self, "trace_dir", Path("runs/traces/tts"))
        if not Path(trace_dir).exists():
            return []
        return sorted(Path(trace_dir).glob("*.jsonl"), key=lambda path: path.stat().st_mtime, reverse=True)

    def list_trace_summaries(
        self,
        *,
        limit: int = 20,
        offset: int = 0,
        runtime_profile: Optional[str] = None,
        event_type: Optional[str] = None,
        request_id: Optional[str] = None,
        contains_error: Optional[bool] = None,
        include_events: bool = False,
    ) -> Dict[str, Any]:
        matched = []
        for trace_path in self._iter_trace_paths():
            trace_id = trace_path.stem
            events = self.load_trace_events(trace_id)
            if runtime_profile and not any(event.get("runtime_profile") == runtime_profile for event in events):
                continue
            if event_type and not any(event.get("event_type") == event_type for event in events):
                continue
            if request_id and not any(event.get("request_id") == request_id for event in events):
                continue
            has_error = any(event.get("event_type") == "error" for event in events)
            if contains_error is not None and has_error != contains_error:
                continue
            summary = self._trace_summary_from_events(trace_id, trace_path, events)
            if not include_events:
                summary.pop("events", None)
            matched.append(summary)
        total = len(matched)
        return {
            "items": matched[offset : offset + limit],
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    def purge_old_traces(self, older_than_days: int) -> Dict[str, Any]:
        cutoff = time.time() - (older_than_days * 86400)
        deleted = []
        kept = 0
        for trace_path in self._iter_trace_paths():
            if trace_path.stat().st_mtime < cutoff:
                trace_path.unlink(missing_ok=True)
                deleted.append(trace_path.name)
            else:
                kept += 1
        return {
            "deleted_count": len(deleted),
            "kept_count": kept,
            "deleted": deleted,
            "older_than_days": older_than_days,
        }

    def get_trace_summary(self, trace_id: str) -> Dict[str, Any]:
        events = self.load_trace_events(trace_id)
        return self._trace_summary_from_events(trace_id, self._trace_path(trace_id), events)

    def record_feedback(
        self,
        trace_id: str,
        score: int,
        comment: Optional[str] = None,
        preferred_audio_uri: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Validates and persists user feedback for a specific trace."""
        # Validate that the trace exists
        events = self.load_trace_events(trace_id)
        request_id = events[0]["request_id"]
        runtime_profile = events[0].get("runtime_profile", "base")

        feedback_data = {
            "trace_id": trace_id,
            "score": score,
        }
        if comment is not None:
            feedback_data["comment"] = comment
        if preferred_audio_uri is not None:
            feedback_data["preferred_audio_uri"] = preferred_audio_uri
        if metadata is not None:
            feedback_data["metadata"] = metadata
            
        self._validate_feedback_payload(feedback_data)

        # Emit the feedback event into the trace log
        trace = TraceContext(trace_id=trace_id, request_id=request_id, span_id=str(uuid4()))
        tags = {}
        if comment is not None:
            tags["feedback_comment"] = comment
        if preferred_audio_uri is not None:
            tags["preferred_audio_uri"] = preferred_audio_uri
            
        event = self.emit_trace_event(
            request_id=request_id,
            trace=trace,
            event_type="feedback_submitted",
            runtime_profile=runtime_profile,
            metrics={"feedback_score": score},
            tags=tags,
        )
        return event

    def _build_response(
        self,
        request_id: str,
        runtime_profile: str,
        trace: TraceContext,
        status: str = "completed",
        audio_uri: Optional[str] = None,
        latency_ms: Optional[int] = None,
        duration_ms: Optional[int] = None,
        error: Optional[Dict[str, str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        response_metadata = dict(metadata or {})
        response_metadata.setdefault("trace_path", str(self._trace_path(trace.trace_id)))
        response = {
            "request_id": request_id,
            "status": status,
            "model_version": self.model_version,
            "architecture_version": self.architecture_version,
            "runtime_profile": runtime_profile,
            "sample_rate": 24000,
            "trace_id": trace.trace_id,
            "metadata": response_metadata,
        }
        if audio_uri is not None:
            response["audio_uri"] = audio_uri
        if latency_ms is not None:
            response["latency_ms"] = latency_ms
        if duration_ms is not None:
            response["duration_ms"] = duration_ms
        if error is not None:
            response["error"] = error
        return self._validate_response_payload(response)

    def build_trace_event(
        self,
        request_id: str,
        trace: TraceContext,
        event_type: str,
        runtime_profile: str,
        representation_type: str = "factorized_codec",
        metrics: Optional[Dict[str, Any]] = None,
        tags: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        event_tags = dict(tags or {})
        timestamp = event_tags.pop("timestamp", None) or datetime.now(timezone.utc).isoformat()
        event = {
            "trace_id": trace.trace_id,
            "request_id": request_id,
            "span_id": trace.span_id or trace.request_id,
            "parent_span_id": trace.parent_span_id,
            "service_name": "korean_tts",
            "domain": "tts",
            "architecture_version": self.architecture_version,
            "model_version": self.model_version,
            "runtime_profile": runtime_profile,
            "representation_type": representation_type,
            "event_type": event_type,
            "timestamp": timestamp,
            "metrics": metrics or {},
            "tags": event_tags,
        }
        event = {key: value for key, value in event.items() if value is not None}
        return self._validate_trace_payload(event)

    def emit_trace_event(
        self,
        request_id: str,
        trace: TraceContext,
        event_type: str,
        runtime_profile: str,
        representation_type: str = "factorized_codec",
        metrics: Optional[Dict[str, Any]] = None,
        tags: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        event = self.build_trace_event(
            request_id=request_id,
            trace=trace,
            event_type=event_type,
            runtime_profile=runtime_profile,
            representation_type=representation_type,
            metrics=metrics,
            tags=tags,
        )
        trace_path = self._persist_trace_event(event)
        if trace_path is not None:
            event.setdefault("tags", {})["trace_path"] = trace_path
        return event

    def _response_metadata(
        self,
        request_id: str,
        runtime_profile: str,
        text: str,
        reference_wav: Optional[str],
        input_format: str = "plain",
        extra_metadata: Optional[Dict[str, Any]] = None,
    ):
        metadata = {
            "text_length": len(text),
            "has_reference_audio": bool(reference_wav),
            "runtime_profile": runtime_profile,
            "request_id": request_id,
            "input_format": input_format,
        }
        if extra_metadata:
            metadata.update(extra_metadata)
        return metadata

    def _synthesize_plain_audio(
        self,
        text: str,
        reference_wav: Optional[str],
        runtime_profile: str,
        trace: TraceContext,
        text_metadata: Optional[Dict[str, Any]] = None,
    ) -> AudioBatch:
        return self.infer.synthesize(
            text=text,
            reference_wav=reference_wav,
            runtime_profile=runtime_profile,
            trace_id=trace.trace_id,
            text_metadata=text_metadata,
        )

    def _synthesize_ssml_audio(
        self,
        request_id: str,
        ssml: str,
        reference_wav: Optional[str],
        runtime_profile: str,
        trace: TraceContext,
        allow_unsupported_ssml: bool = False,
    ) -> AudioBatch:
        document = parse_ssml_document(ssml, allow_unsupported=allow_unsupported_ssml)
        speech_segment_count = sum(1 for op in document.operations if isinstance(op, SSMLSpeechSegment))
        break_count = sum(1 for op in document.operations if isinstance(op, SSMLBreak))
        mark_count = sum(1 for op in document.operations if isinstance(op, SSMLMark))
        audio_insert_count = sum(1 for op in document.operations if isinstance(op, SSMLAudio))
        phoneme_segment_count = sum(
            1 for op in document.operations if isinstance(op, SSMLSpeechSegment) and op.phoneme_override
        )
        lexicon_resolved_count = 0
        direct_phoneme_count = 0
        unresolved_phoneme_count = 0

        def _segment_text_metadata(segment: SSMLSpeechSegment) -> Dict[str, Any]:
            nonlocal lexicon_resolved_count, direct_phoneme_count, unresolved_phoneme_count
            metadata = dict(segment.metadata or {})
            metadata["rate_scale"] = segment.rate_scale
            metadata["pitch_scale"] = segment.pitch_scale
            resolved_phoneme, resolution_source = resolve_phoneme_override(
                segment.phoneme_override,
                surface_text=metadata.get("surface_text") or segment.text,
                lexicon=self.ssml_phoneme_lexicon,
            )
            if resolved_phoneme:
                metadata["phoneme_override"] = resolved_phoneme
            if resolution_source:
                metadata["phoneme_override_source"] = resolution_source
            if resolution_source == "lexicon":
                lexicon_resolved_count += 1
            elif resolution_source == "direct":
                direct_phoneme_count += 1
            elif resolution_source == "unresolved":
                unresolved_phoneme_count += 1
            return metadata

        self.emit_trace_event(
            request_id=request_id,
            trace=trace,
            event_type="ssml_parsed",
            runtime_profile=runtime_profile,
            metrics={
                "operation_count": len(document.operations),
                "speech_segment_count": speech_segment_count,
                "break_count": break_count,
                "mark_count": mark_count,
                "audio_insert_count": audio_insert_count,
                "phoneme_segment_count": phoneme_segment_count,
                "phoneme_lexicon_entry_count": len(self.ssml_phoneme_lexicon),
            },
            tags={
                "warning_count": len(document.warnings),
                "input_format": "ssml",
                "ssml_asset_base_dir": str(self.ssml_asset_base_dir),
                "ssml_phoneme_lexicon_path": (
                    str(self.ssml_phoneme_lexicon_path) if self.ssml_phoneme_lexicon_path else None
                ),
            },
        )
        audio = render_ssml_document(
            document,
            synthesize_segment=lambda segment: self._synthesize_plain_audio(
                text=segment.text,
                reference_wav=reference_wav,
                runtime_profile=runtime_profile,
                trace=trace,
                text_metadata=_segment_text_metadata(segment),
            ),
            sample_rate=24000,
            asset_base_dir=self.ssml_asset_base_dir,
        )
        self.emit_trace_event(
            request_id=request_id,
            trace=trace,
            event_type="ssml_rendered",
            runtime_profile=runtime_profile,
            metrics={
                "speech_segment_count": speech_segment_count,
                "break_count": break_count,
                "mark_count": mark_count,
                "audio_insert_count": audio_insert_count,
                "phoneme_segment_count": phoneme_segment_count,
                "phoneme_lexicon_resolved_count": lexicon_resolved_count,
                "phoneme_direct_count": direct_phoneme_count,
                "phoneme_unresolved_count": unresolved_phoneme_count,
            },
            tags={
                "warning_count": len(document.warnings),
                "input_format": "ssml",
                "ssml_asset_base_dir": str(self.ssml_asset_base_dir),
                "ssml_phoneme_lexicon_path": (
                    str(self.ssml_phoneme_lexicon_path) if self.ssml_phoneme_lexicon_path else None
                ),
            },
        )
        return audio

    def _synthesize_audio(
        self,
        request_id: str,
        text: Optional[str] = None,
        ssml: Optional[str] = None,
        input_format: str = "plain",
        reference_wav: Optional[str] = None,
        runtime_profile: str = "base",
        trace_id: Optional[str] = None,
        parent_span_id: Optional[str] = None,
        allow_unsupported_ssml: bool = False,
    ):
        trace = self._build_trace(request_id, trace_id=trace_id, parent_span_id=parent_span_id)
        content = ssml if input_format == "ssml" and ssml else (text or "")
        request_tags = self._response_metadata(
            request_id,
            runtime_profile,
            content,
            reference_wav,
            input_format=input_format,
        )
        self.emit_trace_event(
            request_id=request_id,
            trace=trace,
            event_type="request_received",
            runtime_profile=runtime_profile,
            tags=request_tags,
        )
        started = time.perf_counter()
        try:
            if input_format == "ssml":
                if not ssml:
                    raise TTSServiceError(
                        code="missing_ssml",
                        message="ssml input_format requires an ssml payload.",
                        status_code=422,
                        request_id=request_id,
                        trace_id=trace.trace_id,
                        runtime_profile=runtime_profile,
                    )
                audio = self._synthesize_ssml_audio(
                    request_id=request_id,
                    ssml=ssml,
                    reference_wav=reference_wav,
                    runtime_profile=runtime_profile,
                    trace=trace,
                    allow_unsupported_ssml=allow_unsupported_ssml,
                )
            else:
                if not text:
                    raise TTSServiceError(
                        code="missing_text",
                        message="plain input_format requires text.",
                        status_code=422,
                        request_id=request_id,
                        trace_id=trace.trace_id,
                        runtime_profile=runtime_profile,
                    )
                audio = self._synthesize_plain_audio(
                    text=text,
                    reference_wav=reference_wav,
                    runtime_profile=runtime_profile,
                    trace=trace,
                )
        except SSMLParseError as exc:
            self.emit_trace_event(
                request_id=request_id,
                trace=trace,
                event_type="error",
                runtime_profile=runtime_profile,
                tags={"error_code": "ssml_parse_failed", "error_message": str(exc)},
            )
            raise TTSServiceError(
                code="ssml_parse_failed",
                message=str(exc),
                status_code=400,
                request_id=request_id,
                trace_id=trace.trace_id,
                runtime_profile=runtime_profile,
            ) from exc
        except TTSServiceError:
            raise
        except Exception as exc:
            self.emit_trace_event(
                request_id=request_id,
                trace=trace,
                event_type="error",
                runtime_profile=runtime_profile,
                tags={"error_code": "synthesis_failed", "error_message": str(exc)},
            )
            raise TTSServiceError(
                code="synthesis_failed",
                message=str(exc),
                status_code=500,
                request_id=request_id,
                trace_id=trace.trace_id,
                runtime_profile=runtime_profile,
            ) from exc
        latency_ms = int((time.perf_counter() - started) * 1000)
        duration_ms = int((audio.waveform.shape[-1] / max(audio.sample_rate, 1)) * 1000)
        planner_metrics = {}
        if isinstance(audio.metadata, dict):
            if "predicted_total_frames" in audio.metadata:
                planner_metrics["predicted_total_frames"] = audio.metadata["predicted_total_frames"]
            if "planner_version" in audio.metadata:
                planner_metrics["planner_version"] = audio.metadata["planner_version"]
        if planner_metrics:
            self.emit_trace_event(
                request_id=request_id,
                trace=trace,
                event_type="planner_finished",
                runtime_profile=runtime_profile,
                metrics=planner_metrics,
                tags=request_tags,
            )
        metrics = {"latency_ms": latency_ms, "duration_ms": duration_ms}
        self.emit_trace_event(
            request_id=request_id,
            trace=trace,
            event_type="generation_finished",
            runtime_profile=runtime_profile,
            metrics=metrics,
            tags=request_tags,
        )
        self.emit_trace_event(
            request_id=request_id,
            trace=trace,
            event_type="decode_finished",
            runtime_profile=runtime_profile,
            metrics=metrics,
            tags=request_tags,
        )
        return audio, trace, latency_ms, duration_ms

    def synthesize_to_file(
        self,
        request_id: str,
        text: Optional[str] = None,
        ssml: Optional[str] = None,
        input_format: str = "plain",
        reference_wav: Optional[str] = None,
        runtime_profile: str = "base",
        output_path: str = "ko_output.wav",
        trace_id: Optional[str] = None,
        parent_span_id: Optional[str] = None,
        allow_unsupported_ssml: bool = False,
    ) -> Dict[str, Any]:
        audio, trace, latency_ms, duration_ms = self._synthesize_audio(
            request_id=request_id,
            text=text,
            ssml=ssml,
            input_format=input_format,
            reference_wav=reference_wav,
            runtime_profile=runtime_profile,
            trace_id=trace_id,
            parent_span_id=parent_span_id,
            allow_unsupported_ssml=allow_unsupported_ssml,
        )
        output_path_obj = Path(output_path)
        try:
            output_path_obj.parent.mkdir(parents=True, exist_ok=True)
            save_audio_batch(audio, str(output_path_obj), output_format="wav")
        except Exception as exc:
            self.emit_trace_event(
                request_id=request_id,
                trace=trace,
                event_type="error",
                runtime_profile=runtime_profile,
                tags={"error_code": "audio_write_failed", "error_message": str(exc)},
            )
            raise TTSServiceError(
                code="audio_write_failed",
                message=str(exc),
                status_code=500,
                request_id=request_id,
                trace_id=trace.trace_id,
                runtime_profile=runtime_profile,
            ) from exc
        response = self._build_response(
            request_id=request_id,
            runtime_profile=runtime_profile,
            trace=trace,
            audio_uri=str(output_path_obj),
            latency_ms=latency_ms,
            duration_ms=duration_ms,
            metadata=self._response_metadata(
                request_id,
                runtime_profile,
                ssml if input_format == "ssml" and ssml else (text or ""),
                reference_wav,
                input_format=input_format,
                extra_metadata=dict(audio.metadata or {}),
            ),
        )
        self.emit_trace_event(
            request_id=request_id,
            trace=trace,
            event_type="response_sent",
            runtime_profile=runtime_profile,
            metrics={"latency_ms": latency_ms, "duration_ms": duration_ms},
            tags={"audio_uri": str(output_path_obj)},
        )
        return response

    def response_for_error(
        self,
        request_id: str,
        runtime_profile: str,
        code: str,
        message: str,
        trace_id: Optional[str] = None,
        status_code: int = 400,
    ) -> Dict[str, Any]:
        trace = self._build_trace(request_id, trace_id=trace_id)
        self.emit_trace_event(
            request_id=request_id,
            trace=trace,
            event_type="error",
            runtime_profile=runtime_profile,
            metrics={"status_code": status_code},
            tags={"error_code": code, "error_message": message},
        )
        return self._build_response(
            request_id=request_id,
            runtime_profile=runtime_profile,
            trace=trace,
            status="failed",
            error={"code": code, "message": message},
            metadata={"status_code": status_code},
        )

    def synthesize_to_bytes(
        self,
        request_id: str,
        text: Optional[str] = None,
        ssml: Optional[str] = None,
        input_format: str = "plain",
        reference_wav: Optional[str] = None,
        runtime_profile: str = "base",
        trace_id: Optional[str] = None,
        parent_span_id: Optional[str] = None,
        emit_response_event: bool = True,
        output_format: str = "wav",
        allow_unsupported_ssml: bool = False,
    ) -> tuple[bytes, Dict[str, Any]]:
        audio, trace, latency_ms, duration_ms = self._synthesize_audio(
            request_id=request_id,
            text=text,
            ssml=ssml,
            input_format=input_format,
            reference_wav=reference_wav,
            runtime_profile=runtime_profile,
            trace_id=trace_id,
            parent_span_id=parent_span_id,
            allow_unsupported_ssml=allow_unsupported_ssml,
        )
        if output_format == "pcm16":
            audio_bytes = audio_batch_to_pcm16_bytes(audio)
        else:
            audio_bytes = audio_batch_to_bytes(audio, output_format=output_format)
        response = self._build_response(
            request_id=request_id,
            runtime_profile=runtime_profile,
            trace=trace,
            latency_ms=latency_ms,
            duration_ms=duration_ms,
            metadata=self._response_metadata(
                request_id,
                runtime_profile,
                ssml if input_format == "ssml" and ssml else (text or ""),
                reference_wav,
                input_format=input_format,
                extra_metadata=dict(audio.metadata or {}),
            ),
        )
        if emit_response_event:
            self.emit_trace_event(
                request_id=request_id,
                trace=trace,
                event_type="response_sent",
                runtime_profile=runtime_profile,
                metrics={"latency_ms": latency_ms, "duration_ms": duration_ms},
                tags={"streaming": False, "byte_length": len(audio_bytes)},
            )
        return audio_bytes, response

    def stream_bytes(
        self,
        request_id: str,
        text: Optional[str] = None,
        ssml: Optional[str] = None,
        input_format: str = "plain",
        reference_wav: Optional[str] = None,
        runtime_profile: str = "base",
        chunk_size: int = 4096,
        trace_id: Optional[str] = None,
        parent_span_id: Optional[str] = None,
        output_format: str = "wav",
        allow_unsupported_ssml: bool = False,
    ):
        if input_format == "ssml":
            audio_bytes, response = self.synthesize_to_bytes(
                request_id=request_id,
                text=text,
                ssml=ssml,
                input_format=input_format,
                reference_wav=reference_wav,
                runtime_profile=runtime_profile,
                trace_id=trace_id,
                parent_span_id=parent_span_id,
                emit_response_event=False,
                output_format=output_format,
                allow_unsupported_ssml=allow_unsupported_ssml,
            )
            trace = self._build_trace(
                request_id=request_id,
                trace_id=response["trace_id"],
                parent_span_id=parent_span_id,
            )
            for start in range(0, len(audio_bytes), chunk_size):
                yield audio_bytes[start : start + chunk_size]
            self.emit_trace_event(
                request_id=request_id,
                trace=trace,
                event_type="response_sent",
                runtime_profile=runtime_profile,
                metrics={"chunk_size": chunk_size, "byte_length": len(audio_bytes)},
                tags={"streaming": True, "output_format": output_format, "input_format": input_format},
            )
            return

        if runtime_profile == "streaming" or output_format == "pcm16":
            trace = self._build_trace(request_id=request_id, trace_id=trace_id, parent_span_id=parent_span_id)
            self.emit_trace_event(
                request_id=request_id,
                trace=trace,
                event_type="request_received",
                runtime_profile=runtime_profile,
                tags=self._response_metadata(
                    request_id,
                    runtime_profile,
                    text or "",
                    reference_wav,
                    input_format=input_format,
                ),
            )
            chunk_count = 0
            total_bytes = 0
            for chunk in self.infer.generate_stream(
                text=text or "",
                reference_wav=reference_wav,
                runtime_profile=runtime_profile,
                chunk_size=chunk_size,
                output_format=output_format,
                trace_id=trace.trace_id,
            ):
                chunk_count += 1
                total_bytes += len(chunk)
                self.emit_trace_event(
                    request_id=request_id,
                    trace=trace,
                    event_type="response_sent",
                    runtime_profile=runtime_profile,
                    metrics={"chunk_index": chunk_count, "chunk_size": len(chunk)},
                    tags={"streaming": True, "output_format": output_format, "input_format": input_format},
                )
                yield chunk
            self.emit_trace_event(
                request_id=request_id,
                trace=trace,
                event_type="decode_finished",
                runtime_profile=runtime_profile,
                metrics={"chunk_count": chunk_count, "byte_length": total_bytes},
                tags={"streaming": True, "output_format": output_format, "input_format": input_format},
            )
            return

        audio_bytes, response = self.synthesize_to_bytes(
            request_id=request_id,
            text=text,
            ssml=ssml,
            input_format=input_format,
            reference_wav=reference_wav,
            runtime_profile=runtime_profile,
            trace_id=trace_id,
            parent_span_id=parent_span_id,
            emit_response_event=False,
            output_format=output_format,
            allow_unsupported_ssml=allow_unsupported_ssml,
        )
        trace = self._build_trace(
            request_id=request_id,
            trace_id=response["trace_id"],
            parent_span_id=parent_span_id,
        )
        for start in range(0, len(audio_bytes), chunk_size):
            yield audio_bytes[start : start + chunk_size]
        self.emit_trace_event(
            request_id=request_id,
            trace=trace,
            event_type="response_sent",
            runtime_profile=runtime_profile,
            metrics={"chunk_size": chunk_size, "byte_length": len(audio_bytes)},
            tags={"streaming": True, "output_format": output_format, "input_format": input_format},
        )
