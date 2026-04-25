from __future__ import annotations

from services.common import BaseRuntimeService, ServiceDescriptor


class STTRuntimeService(BaseRuntimeService):
    def __init__(self, architecture_version: str = "v0.1.0", model_version: str = "stub"):
        super().__init__(
            ServiceDescriptor(
                service_name="korean_stt",
                domain="stt",
                architecture_version=architecture_version,
                model_version=model_version,
                runtime_profiles=["batch", "streaming"],
            )
        )

    def transcribe(self, request_id: str, trace_id: str, audio_uri: str):
        return self.build_placeholder_result(
            request_id=request_id,
            trace_id=trace_id,
            status="not_implemented",
            metadata={"audio_uri": audio_uri},
        )

    def get_trace_summary(self, trace_id: str) -> dict[str, object]:
        return {"trace_id": trace_id, "service_name": self.descriptor.service_name, "status": "not_implemented"}
