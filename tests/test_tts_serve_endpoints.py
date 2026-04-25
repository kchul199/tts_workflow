import json
import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

import src.serve as serve


class FakeRuntimeService:
    def __init__(
        self,
        model_path=None,
        device=None,
        config=None,
        architecture_version="v1.0.0",
        model_version="latest_model",
        trace_dir=None,
        ssml_asset_base_dir=None,
        ssml_phoneme_lexicon_path=None,
        persist_traces=True,
        validate_payloads=True,
    ):
        self.architecture_version = architecture_version
        self.model_version = model_version
        self.trace_dir = Path(trace_dir or "runs/traces/tts")
        self.trace_dir.mkdir(parents=True, exist_ok=True)
        self.persist_traces = persist_traces
        self.validate_payloads = validate_payloads
        self.trace_retention_days = 7
        self._events = {}

    def _trace_path(self, trace_id: str) -> Path:
        return self.trace_dir / f"{trace_id}.jsonl"

    def _append_event(self, trace_id: str, request_id: str, runtime_profile: str, event_type: str):
        event = {
            "trace_id": trace_id,
            "request_id": request_id,
            "service_name": "korean_tts",
            "domain": "tts",
            "runtime_profile": runtime_profile,
            "event_type": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "metrics": {},
            "tags": {},
        }
        self._events.setdefault(trace_id, []).append(event)
        if self.persist_traces:
            with self._trace_path(trace_id).open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(event, ensure_ascii=False) + "\n")
        return event

    def synthesize_to_file(
        self,
        request_id,
        text=None,
        ssml=None,
        input_format="plain",
        reference_wav=None,
        runtime_profile="base",
        output_path="out.wav",
        trace_id=None,
        parent_span_id=None,
        allow_unsupported_ssml=False,
    ):
        trace_id = trace_id or f"trace-{request_id}"
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"RIFFfakewav")
        self._append_event(trace_id, request_id, runtime_profile, "request_received")
        self._append_event(trace_id, request_id, runtime_profile, "generation_finished")
        self._append_event(trace_id, request_id, runtime_profile, "response_sent")
        return {
            "request_id": request_id,
            "status": "completed",
            "model_version": self.model_version,
            "architecture_version": self.architecture_version,
            "runtime_profile": runtime_profile,
            "sample_rate": 24000,
            "audio_uri": str(output_path),
            "latency_ms": 12,
            "duration_ms": 320,
            "trace_id": trace_id,
            "metadata": {
                "trace_path": str(self._trace_path(trace_id)),
                "text_length": len((ssml or text or "")),
                "input_format": input_format,
            },
        }

    def stream_bytes(
        self,
        request_id,
        text=None,
        ssml=None,
        input_format="plain",
        reference_wav=None,
        runtime_profile="streaming",
        chunk_size=4096,
        trace_id=None,
        parent_span_id=None,
        output_format="pcm16",
        allow_unsupported_ssml=False,
    ):
        trace_id = trace_id or f"trace-{request_id}"
        self._append_event(trace_id, request_id, runtime_profile, "request_received")
        for chunk in (b"\x00\x01" * 128, b"\x02\x03" * 128):
            self._append_event(trace_id, request_id, runtime_profile, "response_sent")
            yield chunk
        self._append_event(trace_id, request_id, runtime_profile, "decode_finished")

    def get_trace_summary(self, trace_id: str):
        events = list(self._events.get(trace_id, []))
        last_event = events[-1] if events else None
        return {
            "trace_id": trace_id,
            "trace_path": str(self._trace_path(trace_id)),
            "event_count": len(events),
            "last_event_type": last_event["event_type"] if last_event else None,
            "runtime_profile": last_event["runtime_profile"] if last_event else None,
            "request_id": last_event["request_id"] if last_event else None,
            "events": events,
        }

    def list_trace_summaries(
        self,
        limit=20,
        offset=0,
        runtime_profile=None,
        event_type=None,
        request_id=None,
        contains_error=None,
        include_events=False,
    ):
        items = []
        for trace_id, events in self._events.items():
            if runtime_profile and not any(event["runtime_profile"] == runtime_profile for event in events):
                continue
            if event_type and not any(event["event_type"] == event_type for event in events):
                continue
            if request_id and not any(event["request_id"] == request_id for event in events):
                continue
            error_count = sum(1 for event in events if event["event_type"] == "error")
            if contains_error is not None and bool(error_count) != contains_error:
                continue
            last_event = events[-1] if events else None
            summary = {
                "trace_id": trace_id,
                "trace_path": str(self._trace_path(trace_id)),
                "event_count": len(events),
                "last_event_type": last_event["event_type"] if last_event else None,
                "runtime_profile": last_event["runtime_profile"] if last_event else None,
                "request_id": last_event["request_id"] if last_event else None,
                "error_count": error_count,
            }
            if include_events:
                summary["events"] = events
            items.append(summary)
        return {"items": items[offset : offset + limit], "total": len(items), "limit": limit, "offset": offset}

    def purge_old_traces(self, older_than_days: int):
        deleted = list(self._events.keys())
        self._events = {}
        for trace_id in deleted:
            trace_path = self._trace_path(trace_id)
            if trace_path.exists():
                trace_path.unlink()
        return {"deleted_count": len(deleted), "kept_count": 0, "deleted": deleted, "older_than_days": older_than_days}

    def response_for_error(
        self,
        request_id,
        runtime_profile,
        code,
        message,
        trace_id=None,
        status_code=400,
    ):
        trace_id = trace_id or f"trace-{request_id}"
        self._append_event(trace_id, request_id, runtime_profile, "error")
        return {
            "request_id": request_id,
            "status": "failed",
            "model_version": self.model_version,
            "architecture_version": self.architecture_version,
            "runtime_profile": runtime_profile,
            "sample_rate": 24000,
            "trace_id": trace_id,
            "error": {"code": code, "message": message},
            "metadata": {"status_code": status_code, "trace_path": str(self._trace_path(trace_id))},
        }


class TestTTSServeEndpoints(unittest.TestCase):
    def setUp(self):
        self.tempdir = TemporaryDirectory()
        self.trace_dir = Path(self.tempdir.name) / "traces"
        self.output_dir = Path(self.tempdir.name) / "outputs"
        self.config = {
            "service": {
                "architecture_version": "v1.0.0",
                "model_version": "test_model",
                "runtime_profile_default": "base",
                "trace_dir": str(self.trace_dir),
                "ssml_asset_base_dir": str(Path(self.tempdir.name) / "assets"),
                "ssml_phoneme_lexicon_path": str(Path(self.tempdir.name) / "phoneme_lexicon.yaml"),
                "trace_retention_days": 7,
                "persist_traces": True,
                "validate_payloads": True,
                "output_dir": str(self.output_dir),
            }
        }
        self.patches = [
            patch.object(serve, "_load_serve_config", return_value=self.config),
            patch.object(serve, "TTSRuntimeService", FakeRuntimeService),
        ]
        for patcher in self.patches:
            patcher.start()
        serve.tts_service = None
        serve.serve_config = {}
        self.client_ctx = TestClient(serve.app)
        self.client = self.client_ctx.__enter__()

    def tearDown(self):
        self.client_ctx.__exit__(None, None, None)
        for patcher in reversed(self.patches):
            patcher.stop()
        serve.tts_service = None
        serve.serve_config = {}
        self.tempdir.cleanup()

    def test_sync_tts_and_trace_lookup(self):
        payload = {
            "request_id": "req-sync-1",
            "text": "동기 합성 테스트입니다.",
            "runtime_profile": "base",
            "output_format": "wav",
            "trace": {"trace_id": "trace-sync-1"},
        }

        response = self.client.post("/v1/tts", json=payload)

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["trace_id"], "trace-sync-1")
        self.assertTrue(Path(body["audio_uri"]).exists())
        trace_response = self.client.get("/v1/traces/trace-sync-1")
        self.assertEqual(trace_response.status_code, 200)
        trace_body = trace_response.json()
        self.assertEqual(trace_body["trace_id"], "trace-sync-1")
        self.assertGreaterEqual(trace_body["event_count"], 3)

    def test_ssml_sync_request(self):
        payload = {
            "request_id": "req-ssml-1",
            "input_format": "ssml",
            "ssml": "<speak>안녕하세요<break time='300ms'/>반갑습니다</speak>",
            "runtime_profile": "base",
            "output_format": "wav",
            "trace": {"trace_id": "trace-ssml-1"},
        }

        response = self.client.post("/v1/tts", json=payload)

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["trace_id"], "trace-ssml-1")
        self.assertEqual(body["metadata"]["input_format"], "ssml")

    def test_trace_list_endpoint(self):
        payload = {
            "request_id": "req-sync-2",
            "text": "trace list 테스트입니다.",
            "runtime_profile": "base",
            "output_format": "wav",
            "trace": {"trace_id": "trace-sync-2"},
        }

        self.client.post("/v1/tts", json=payload)
        response = self.client.get("/v1/traces?limit=5")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertGreaterEqual(body["total"], 1)
        self.assertEqual(body["limit"], 5)

    def test_trace_purge_endpoint(self):
        payload = {
            "request_id": "req-sync-3",
            "text": "trace purge 테스트입니다.",
            "runtime_profile": "base",
            "output_format": "wav",
            "trace": {"trace_id": "trace-sync-3"},
        }

        self.client.post("/v1/tts", json=payload)
        response = self.client.delete("/v1/traces?older_than_days=0")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertGreaterEqual(body["deleted_count"], 1)

    def test_streaming_endpoint_returns_pcm16(self):
        payload = {
            "request_id": "req-stream-1",
            "text": "스트리밍 합성 테스트입니다.",
            "runtime_profile": "streaming",
            "output_format": "pcm16",
            "stream": True,
            "trace": {"trace_id": "trace-stream-1"},
        }

        response = self.client.post("/v1/tts/stream", json=payload)

        self.assertEqual(response.status_code, 200)
        self.assertIn("audio/L16", response.headers["content-type"])
        self.assertGreater(len(response.content), 0)
        trace_body = self.client.get("/v1/traces/trace-stream-1").json()
        self.assertGreaterEqual(trace_body["event_count"], 3)

    def test_streaming_endpoint_rejects_non_pcm16(self):
        payload = {
            "request_id": "req-stream-2",
            "text": "형식 검증 테스트입니다.",
            "runtime_profile": "streaming",
            "output_format": "wav",
            "stream": True,
            "trace": {"trace_id": "trace-stream-2"},
        }

        response = self.client.post("/v1/tts/stream", json=payload)

        self.assertEqual(response.status_code, 400)
        body = response.json()
        self.assertEqual(body["status"], "failed")
        self.assertEqual(body["error"]["code"], "unsupported_stream_output_format")
        self.assertIn("X-Trace-Id", response.headers)

    def test_validation_error_is_structured(self):
        payload = {
            "request_id": "req-invalid-1",
            "runtime_profile": "base",
            "output_format": "wav",
        }

        response = self.client.post("/v1/tts", json=payload)

        self.assertEqual(response.status_code, 422)
        body = response.json()
        self.assertEqual(body["status"], "failed")
        self.assertEqual(body["error"]["code"], "validation_error")
        self.assertIn("X-Trace-Id", response.headers)


if __name__ == "__main__":
    unittest.main()
