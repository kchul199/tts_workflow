import unittest

from services.tts.runtime.api_models import (
    TTSInferenceRequestModel,
    TTSInferenceResponseModel,
    TTSTraceEventModel,
)


class TestTTSAPIModels(unittest.TestCase):
    def test_request_model(self):
        model = TTSInferenceRequestModel(
            request_id="req-1",
            text="안녕하세요",
            runtime_profile="base",
        )
        self.assertEqual(model.request_id, "req-1")
        self.assertEqual(model.runtime_profile, "base")

    def test_ssml_request_model(self):
        model = TTSInferenceRequestModel(
            request_id="req-ssml-1",
            input_format="ssml",
            ssml="<speak>안녕하세요<break time='500ms'/>반갑습니다</speak>",
            runtime_profile="base",
        )
        self.assertEqual(model.input_format, "ssml")
        self.assertIsNotNone(model.ssml)

    def test_response_model(self):
        model = TTSInferenceResponseModel(
            request_id="req-1",
            status="completed",
            model_version="latest_model",
            architecture_version="v1.0.0",
            runtime_profile="base",
            sample_rate=24000,
            trace_id="trace-1",
        )
        self.assertEqual(model.status, "completed")

    def test_trace_event_model(self):
        model = TTSTraceEventModel(
            trace_id="trace-1",
            request_id="req-1",
            service_name="korean_tts",
            domain="tts",
            event_type="request_received",
            timestamp="2026-04-20T10:00:00Z",
        )
        self.assertEqual(model.event_type, "request_received")


if __name__ == "__main__":
    unittest.main()
