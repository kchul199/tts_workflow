from __future__ import annotations

from services.common import BaseRuntimeService, ServiceDescriptor


class CallbotRuntimeService(BaseRuntimeService):
    def __init__(self, architecture_version: str = "v0.1.0", model_version: str = "stub"):
        super().__init__(
            ServiceDescriptor(
                service_name="ai_callbot",
                domain="callbot",
                architecture_version=architecture_version,
                model_version=model_version,
                runtime_profiles=["realtime", "post_call"],
            )
        )

    def orchestrate_turn(self, request_id: str, trace_id: str, transcript: str):
        return self.build_placeholder_result(
            request_id=request_id,
            trace_id=trace_id,
            status="not_implemented",
            metadata={"transcript_length": len(transcript)},
        )

    def get_trace_summary(self, trace_id: str) -> dict[str, object]:
        return {"trace_id": trace_id, "service_name": self.descriptor.service_name, "status": "not_implemented"}
