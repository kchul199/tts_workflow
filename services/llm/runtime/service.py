from __future__ import annotations

from services.common import BaseRuntimeService, ServiceDescriptor


class LLMRuntimeService(BaseRuntimeService):
    def __init__(self, architecture_version: str = "v0.1.0", model_version: str = "stub"):
        super().__init__(
            ServiceDescriptor(
                service_name="foundation_llm",
                domain="llm",
                architecture_version=architecture_version,
                model_version=model_version,
                runtime_profiles=["sync", "streaming", "tool_calling"],
            )
        )

    def generate(self, request_id: str, trace_id: str, prompt: str):
        return self.build_placeholder_result(
            request_id=request_id,
            trace_id=trace_id,
            status="not_implemented",
            metadata={"prompt_length": len(prompt)},
        )

    def get_trace_summary(self, trace_id: str) -> dict[str, object]:
        return {"trace_id": trace_id, "service_name": self.descriptor.service_name, "status": "not_implemented"}
