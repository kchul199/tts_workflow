import json
import os
from pathlib import Path
import sys
from typing import Optional
from uuid import uuid4

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from fastapi import Body, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
import uvicorn
import yaml

from services.tts.runtime import (
    TTSFeedbackRequestModel,
    TTSInferenceRequestModel,
    TTSInferenceResponseModel,
    TTSRuntimeService,
    TTSServiceError,
)

app = FastAPI(title="Phase 5 Modern Korean TTS Serving Platform")

CHECKPOINT_PATH = "checkpoints/latest_model.pth"
tts_service = None
serve_config = {}


def _load_serve_config():
    config_path = Path(__file__).resolve().parents[1] / "config" / "tts_serve.yaml"
    with config_path.open("r", encoding="utf-8") as fh:
        config = yaml.safe_load(fh)
    service_cfg = config.setdefault("service", {})
    env_overrides = {
        "checkpoint_path": os.getenv("TTS_CHECKPOINT_PATH"),
        "trace_dir": os.getenv("TTS_TRACE_DIR"),
        "output_dir": os.getenv("TTS_OUTPUT_DIR"),
        "model_version": os.getenv("TTS_MODEL_VERSION"),
        "trace_retention_days": os.getenv("TTS_TRACE_RETENTION_DAYS"),
    }
    for key, value in env_overrides.items():
        if value:
            service_cfg[key] = value

    def _parse_bool_env(name: str):
        value = os.getenv(name)
        if value is None:
            return None
        return value.lower() in {"1", "true", "yes", "on"}

    persist_traces = _parse_bool_env("TTS_PERSIST_TRACES")
    if persist_traces is not None:
        service_cfg["persist_traces"] = persist_traces
    validate_payloads = _parse_bool_env("TTS_VALIDATE_PAYLOADS")
    if validate_payloads is not None:
        service_cfg["validate_payloads"] = validate_payloads
    return config


def _fallback_runtime_service() -> TTSRuntimeService:
    fallback = TTSRuntimeService.__new__(TTSRuntimeService)
    fallback.architecture_version = "v1.0.0"
    fallback.model_version = "latest_model"
    fallback.persist_traces = False
    fallback.validate_payloads = False
    fallback.repo_root = Path(__file__).resolve().parents[1]
    fallback.trace_dir = fallback.repo_root / "runs" / "traces" / "tts"
    fallback.trace_dir.mkdir(parents=True, exist_ok=True)
    fallback.trace_retention_days = 7
    fallback.schemas = {}
    return fallback


def _runtime_service() -> TTSRuntimeService:
    return tts_service if tts_service is not None else _fallback_runtime_service()


def _output_dir() -> Path:
    service_cfg = serve_config.get("service", {})
    output_dir = service_cfg.get("output_dir", "runs/serve_outputs")
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    return output_path


def _resolve_reference_audio(
    reference_wav: Optional[str],
    request_id: str,
    runtime_profile: str,
    trace_id: Optional[str] = None,
) -> Optional[str]:
    if reference_wav is None:
        return None
    if not os.path.exists(reference_wav):
        raise TTSServiceError(
            code="reference_audio_not_found",
            message=f"Reference audio was not found: {reference_wav}",
            status_code=404,
            request_id=request_id,
            trace_id=trace_id,
            runtime_profile=runtime_profile,
        )
    return reference_wav


def _ensure_supported_output_format(
    output_format: str,
    request_id: str,
    runtime_profile: str,
    trace_id: Optional[str] = None,
) -> None:
    if output_format != "wav":
        raise TTSServiceError(
            code="unsupported_output_format",
            message=f"Only wav output is currently supported by the serving layer, got: {output_format}",
            status_code=400,
            request_id=request_id,
            trace_id=trace_id,
            runtime_profile=runtime_profile,
        )


def _ensure_stream_output_format(
    output_format: str,
    request_id: str,
    runtime_profile: str,
    trace_id: Optional[str] = None,
) -> None:
    if output_format != "pcm16":
        raise TTSServiceError(
            code="unsupported_stream_output_format",
            message="True streaming currently requires output_format=pcm16.",
            status_code=400,
            request_id=request_id,
            trace_id=trace_id,
            runtime_profile=runtime_profile,
        )


def _format_validation_message(exc: RequestValidationError) -> str:
    details = []
    for error in exc.errors():
        location = ".".join(str(part) for part in error.get("loc", []))
        details.append(f"{location}: {error.get('msg', 'invalid value')}")
    return "; ".join(details) if details else "Request validation failed."


async def _extract_request_context(request: Request) -> dict:
    request_id = request.query_params.get("request_id") or str(uuid4())
    runtime_profile = request.query_params.get(
        "runtime_profile",
        serve_config.get("service", {}).get("runtime_profile_default", "base"),
    )
    trace_id = None

    if request.method in {"POST", "PUT", "PATCH"}:
        try:
            body = await request.body()
        except RuntimeError:
            body = b""
        if body:
            try:
                parsed = json.loads(body.decode("utf-8"))
            except json.JSONDecodeError:
                parsed = {}
            request_id = parsed.get("request_id", request_id)
            runtime_profile = parsed.get("runtime_profile", runtime_profile)
            trace_id = (parsed.get("trace") or {}).get("trace_id")
    return {
        "request_id": request_id,
        "runtime_profile": runtime_profile,
        "trace_id": trace_id,
    }


def _error_response(
    status_code: int,
    request_id: str,
    runtime_profile: str,
    code: str,
    message: str,
    trace_id: Optional[str] = None,
) -> JSONResponse:
    payload = _runtime_service().response_for_error(
        request_id=request_id,
        runtime_profile=runtime_profile,
        code=code,
        message=message,
        trace_id=trace_id,
        status_code=status_code,
    )
    return JSONResponse(
        status_code=status_code,
        content=payload,
        headers={"X-Trace-Id": payload["trace_id"]},
    )


@app.exception_handler(TTSServiceError)
async def handle_tts_service_error(request: Request, exc: TTSServiceError):
    context = await _extract_request_context(request)
    return _error_response(
        status_code=exc.status_code,
        request_id=exc.request_id or context["request_id"],
        runtime_profile=exc.runtime_profile or context["runtime_profile"],
        code=exc.code,
        message=exc.message,
        trace_id=exc.trace_id or context["trace_id"],
    )


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError):
    context = await _extract_request_context(request)
    return _error_response(
        status_code=422,
        request_id=context["request_id"],
        runtime_profile=context["runtime_profile"],
        code="validation_error",
        message=_format_validation_message(exc),
        trace_id=context["trace_id"],
    )


@app.exception_handler(HTTPException)
async def handle_http_error(request: Request, exc: HTTPException):
    context = await _extract_request_context(request)
    detail = exc.detail if isinstance(exc.detail, str) else json.dumps(exc.detail, ensure_ascii=False)
    return _error_response(
        status_code=exc.status_code,
        request_id=context["request_id"],
        runtime_profile=context["runtime_profile"],
        code="http_error",
        message=detail,
        trace_id=context["trace_id"],
    )


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception):
    context = await _extract_request_context(request)
    return _error_response(
        status_code=500,
        request_id=context["request_id"],
        runtime_profile=context["runtime_profile"],
        code="internal_error",
        message=str(exc),
        trace_id=context["trace_id"],
    )


@app.on_event("startup")
async def load_model():
    global serve_config, tts_service
    print("[Architect's Report] Zero-shot Voice Cloning 엔진 로딩 중...")
    serve_config = _load_serve_config()
    service_cfg = serve_config["service"]
    configured_ckpt = service_cfg.get("checkpoint_path", CHECKPOINT_PATH)
    model_path = configured_ckpt if os.path.exists(configured_ckpt) else None
    _output_dir()
    tts_service = TTSRuntimeService(
        model_path=model_path,
        architecture_version=service_cfg.get("architecture_version", "v1.0.0"),
        model_version=service_cfg.get("model_version", "latest_model"),
        trace_dir=service_cfg.get("trace_dir"),
        ssml_asset_base_dir=service_cfg.get("ssml_asset_base_dir"),
        ssml_phoneme_lexicon_path=service_cfg.get("ssml_phoneme_lexicon_path"),
        persist_traces=bool(service_cfg.get("persist_traces", True)),
        validate_payloads=bool(service_cfg.get("validate_payloads", True)),
    )
    tts_service.trace_retention_days = int(service_cfg.get("trace_retention_days", 7))
    print("[Architect's Report] 화자 복제 엔진 서빙 준비 완료.")


@app.get("/tts/stream")
async def stream_tts(
    text: str = Query(..., min_length=1),
    ref_wav: Optional[str] = Query(None, description="참고할 화자의 WAV 파일 경로"),
    runtime_profile: str = Query("base", description="runtime profile: base/streaming/premium/research"),
    output_format: str = Query("pcm16", description="stream output format: pcm16"),
):
    request_id = str(uuid4())
    _ensure_stream_output_format(output_format, request_id=request_id, runtime_profile=runtime_profile)
    reference_wav = _resolve_reference_audio(ref_wav, request_id=request_id, runtime_profile=runtime_profile)

    def audio_generator():
        for chunk in _runtime_service().stream_bytes(
            request_id=request_id,
            text=text,
            reference_wav=reference_wav,
            runtime_profile=runtime_profile,
            chunk_size=4096,
            output_format=output_format,
        ):
            yield chunk

    return StreamingResponse(
        audio_generator(),
        media_type="audio/L16; rate=24000; channels=1",
    )


@app.get("/tts", response_model=TTSInferenceResponseModel)
async def synthesize_tts(
    text: str = Query(..., min_length=1),
    ref_wav: Optional[str] = Query(None, description="참고할 화자의 WAV 파일 경로"),
    runtime_profile: str = Query("base", description="runtime profile: base/streaming/premium/research"),
):
    request_id = str(uuid4())
    reference_wav = _resolve_reference_audio(ref_wav, request_id=request_id, runtime_profile=runtime_profile)
    output_path = _output_dir() / f"serve_{request_id}.wav"
    return _runtime_service().synthesize_to_file(
        request_id=request_id,
        text=text,
        reference_wav=reference_wav,
        runtime_profile=runtime_profile,
        output_path=str(output_path),
    )


@app.post("/v1/tts", response_model=TTSInferenceResponseModel)
async def synthesize_tts_v1(
    payload: TTSInferenceRequestModel = Body(...),
):
    if payload.stream:
        raise TTSServiceError(
            code="invalid_stream_mode",
            message="Use /v1/tts/stream for streaming requests.",
            status_code=400,
            request_id=payload.request_id,
            trace_id=payload.trace.trace_id if payload.trace else None,
            runtime_profile=payload.runtime_profile,
        )
    _ensure_supported_output_format(
        payload.output_format,
        request_id=payload.request_id,
        runtime_profile=payload.runtime_profile,
        trace_id=payload.trace.trace_id if payload.trace else None,
    )
    reference_wav = _resolve_reference_audio(
        payload.reference_audio_uri,
        request_id=payload.request_id,
        runtime_profile=payload.runtime_profile,
        trace_id=payload.trace.trace_id if payload.trace else None,
    )
    output_path = _output_dir() / f"serve_{payload.request_id}.wav"
    return _runtime_service().synthesize_to_file(
        request_id=payload.request_id,
        text=payload.text,
        ssml=payload.ssml,
        input_format=payload.input_format,
        reference_wav=reference_wav,
        runtime_profile=payload.runtime_profile,
        output_path=str(output_path),
        trace_id=payload.trace.trace_id if payload.trace else None,
        parent_span_id=payload.trace.parent_span_id if payload.trace else None,
        allow_unsupported_ssml=bool(payload.metadata.get("allow_unsupported_ssml", False)),
    )


@app.post("/v1/tts/stream")
async def stream_tts_v1(
    payload: TTSInferenceRequestModel = Body(...),
):
    if not payload.stream:
        raise TTSServiceError(
            code="invalid_stream_mode",
            message="Set stream=true for the streaming endpoint.",
            status_code=400,
            request_id=payload.request_id,
            trace_id=payload.trace.trace_id if payload.trace else None,
            runtime_profile=payload.runtime_profile,
        )
    _ensure_stream_output_format(
        payload.output_format,
        request_id=payload.request_id,
        runtime_profile=payload.runtime_profile,
        trace_id=payload.trace.trace_id if payload.trace else None,
    )
    reference_wav = _resolve_reference_audio(
        payload.reference_audio_uri,
        request_id=payload.request_id,
        runtime_profile=payload.runtime_profile,
        trace_id=payload.trace.trace_id if payload.trace else None,
    )

    def audio_generator():
        for chunk in _runtime_service().stream_bytes(
            request_id=payload.request_id,
            text=payload.text,
            ssml=payload.ssml,
            input_format=payload.input_format,
            reference_wav=reference_wav,
            runtime_profile=payload.runtime_profile,
            chunk_size=4096,
            output_format=payload.output_format,
            trace_id=payload.trace.trace_id if payload.trace else None,
            parent_span_id=payload.trace.parent_span_id if payload.trace else None,
            allow_unsupported_ssml=bool(payload.metadata.get("allow_unsupported_ssml", False)),
        ):
            yield chunk

    headers = {}
    if payload.trace and payload.trace.trace_id:
        headers["X-Trace-Id"] = payload.trace.trace_id
    return StreamingResponse(
        audio_generator(),
        media_type="audio/L16; rate=24000; channels=1",
        headers=headers,
    )


@app.get("/v1/traces")
async def list_traces(
    limit: int = Query(20, ge=1, le=200),
    offset: int = Query(0, ge=0),
    runtime_profile: Optional[str] = Query(None),
    event_type: Optional[str] = Query(None),
    request_id: Optional[str] = Query(None),
    contains_error: Optional[bool] = Query(None),
    include_events: bool = Query(False),
):
    return _runtime_service().list_trace_summaries(
        limit=limit,
        offset=offset,
        runtime_profile=runtime_profile,
        event_type=event_type,
        request_id=request_id,
        contains_error=contains_error,
        include_events=include_events,
    )


@app.get("/v1/traces/{trace_id}")
async def get_trace(trace_id: str):
    return _runtime_service().get_trace_summary(trace_id)


@app.delete("/v1/traces")
async def purge_traces(
    older_than_days: Optional[int] = Query(None, ge=0),
):
    service = _runtime_service()
    retention_days = older_than_days if older_than_days is not None else int(
        getattr(service, "trace_retention_days", 7)
    )
    return service.purge_old_traces(older_than_days=retention_days)


@app.post("/v1/feedback")
async def record_feedback(
    payload: TTSFeedbackRequestModel = Body(...),
):
    """
    Receives and persists user feedback for a specific synthesis trace.
    This event is appended to the trace log for future model alignment (DPO).
    """
    event = _runtime_service().record_feedback(
        trace_id=payload.trace_id,
        score=payload.score,
        comment=payload.comment,
        preferred_audio_uri=payload.preferred_audio_uri,
        metadata=payload.metadata,
    )
    return {
        "status": "recorded",
        "trace_id": payload.trace_id,
        "event_id": event.get("span_id") or event.get("request_id"),
    }


@app.get("/health")
async def health_check():
    service_cfg = serve_config.get("service", {})
    return {
        "status": "healthy",
        "voice_cloning": "enabled",
        "architecture_version": service_cfg.get("architecture_version", "v1.0.0"),
        "runtime_profiles": ["base", "streaming", "premium", "research"],
        "trace_persistence": bool(service_cfg.get("persist_traces", True)),
        "trace_dir": service_cfg.get("trace_dir", "runs/traces/tts"),
        "trace_retention_days": int(service_cfg.get("trace_retention_days", 7)),
        "stream_output_formats": ["pcm16"],
    }


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
