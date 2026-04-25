import os
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from services.tts.runtime.service import TTSRuntimeService


class TestTTSRuntimeService(unittest.TestCase):
    def test_response_shape(self):
        service = TTSRuntimeService.__new__(TTSRuntimeService)
        service.architecture_version = "v1.0.0"
        service.model_version = "latest_model"
        trace = service._build_trace("req-1", trace_id="trace-1")
        response = service._build_response(
            request_id="req-1",
            runtime_profile="base",
            trace=trace,
            audio_uri="out.wav",
        )
        self.assertEqual(response["request_id"], "req-1")
        self.assertEqual(response["trace_id"], "trace-1")
        self.assertEqual(response["runtime_profile"], "base")
        self.assertEqual(response["audio_uri"], "out.wav")

    def test_trace_event_shape(self):
        service = TTSRuntimeService.__new__(TTSRuntimeService)
        service.architecture_version = "v1.0.0"
        service.model_version = "latest_model"
        trace = service._build_trace("req-2", trace_id="trace-2")
        event = service.build_trace_event(
            request_id="req-2",
            trace=trace,
            event_type="request_received",
            runtime_profile="base",
            tags={"source": "test"},
        )
        self.assertEqual(event["trace_id"], "trace-2")
        self.assertEqual(event["event_type"], "request_received")
        self.assertEqual(event["runtime_profile"], "base")

    def test_trace_event_persistence(self):
        with TemporaryDirectory() as tmpdir:
            service = TTSRuntimeService.__new__(TTSRuntimeService)
            service.architecture_version = "v1.0.0"
            service.model_version = "latest_model"
            service.persist_traces = True
            service.validate_payloads = False
            service.trace_dir = Path(tmpdir)
            service.schemas = {}
            trace = service._build_trace("req-3", trace_id="trace-3")

            event = service.emit_trace_event(
                request_id="req-3",
                trace=trace,
                event_type="request_received",
                runtime_profile="base",
                tags={"source": "test"},
            )

            trace_path = Path(tmpdir) / "trace-3.jsonl"
            self.assertTrue(trace_path.exists())
            self.assertIn("trace_path", event["tags"])
            self.assertIn("request_received", trace_path.read_text(encoding="utf-8"))
            summary = service.get_trace_summary("trace-3")
            self.assertEqual(summary["trace_id"], "trace-3")
            self.assertEqual(summary["event_count"], 1)

    def test_error_response_contains_trace_metadata(self):
        with TemporaryDirectory() as tmpdir:
            service = TTSRuntimeService.__new__(TTSRuntimeService)
            service.architecture_version = "v1.0.0"
            service.model_version = "latest_model"
            service.persist_traces = True
            service.validate_payloads = False
            service.trace_dir = Path(tmpdir)
            service.schemas = {}

            response = service.response_for_error(
                request_id="req-4",
                runtime_profile="base",
                code="validation_error",
                message="bad payload",
                trace_id="trace-4",
                status_code=422,
            )

            self.assertEqual(response["status"], "failed")
            self.assertEqual(response["error"]["code"], "validation_error")
            self.assertTrue(response["metadata"]["trace_path"].endswith("trace-4.jsonl"))

    def test_list_trace_summaries_filters_by_error(self):
        with TemporaryDirectory() as tmpdir:
            service = TTSRuntimeService.__new__(TTSRuntimeService)
            service.architecture_version = "v1.0.0"
            service.model_version = "latest_model"
            service.persist_traces = True
            service.validate_payloads = False
            service.trace_dir = Path(tmpdir)
            service.schemas = {}
            trace_ok = service._build_trace("req-5", trace_id="trace-5")
            trace_err = service._build_trace("req-6", trace_id="trace-6")

            service.emit_trace_event("req-5", trace_ok, "request_received", "base", tags={"source": "test"})
            service.emit_trace_event("req-6", trace_err, "error", "base", tags={"source": "test"})

            result = service.list_trace_summaries(limit=10, offset=0, contains_error=True)
            self.assertEqual(result["total"], 1)
            self.assertEqual(result["items"][0]["trace_id"], "trace-6")
            self.assertEqual(result["items"][0]["last_event_type"], "error")

    def test_purge_old_traces_removes_stale_files(self):
        with TemporaryDirectory() as tmpdir:
            service = TTSRuntimeService.__new__(TTSRuntimeService)
            service.architecture_version = "v1.0.0"
            service.model_version = "latest_model"
            service.persist_traces = True
            service.validate_payloads = False
            service.trace_dir = Path(tmpdir)
            service.schemas = {}
            trace = service._build_trace("req-7", trace_id="trace-7")
            service.emit_trace_event("req-7", trace, "request_received", "base", tags={"source": "test"})
            trace_path = Path(tmpdir) / "trace-7.jsonl"
            old_time = time.time() - (10 * 86400)
            os.utime(trace_path, (old_time, old_time))

            result = service.purge_old_traces(older_than_days=7)
            self.assertEqual(result["deleted_count"], 1)
            self.assertFalse(trace_path.exists())


if __name__ == "__main__":
    unittest.main()
