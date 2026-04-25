from __future__ import annotations

from abc import ABC, abstractmethod

from services.common.types import ArtifactReference, ServiceDescriptor, ServiceResult


class BaseAIServiceError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class BaseRuntimeService(ABC):
    def __init__(self, descriptor: ServiceDescriptor):
        self._descriptor = descriptor

    @property
    def descriptor(self) -> ServiceDescriptor:
        return self._descriptor

    def health(self) -> dict[str, object]:
        return {
            "status": "healthy",
            "service_name": self._descriptor.service_name,
            "domain": self._descriptor.domain,
            "architecture_version": self._descriptor.architecture_version,
            "model_version": self._descriptor.model_version,
            "runtime_profiles": self._descriptor.runtime_profiles,
        }

    def build_placeholder_result(
        self,
        request_id: str,
        trace_id: str,
        status: str,
        artifacts: list[ArtifactReference] | None = None,
        metadata: dict[str, object] | None = None,
    ) -> ServiceResult:
        return ServiceResult(
            request_id=request_id,
            trace_id=trace_id,
            status=status,
            descriptor=self._descriptor,
            artifacts=artifacts or [],
            metadata=metadata or {},
        )

    @abstractmethod
    def get_trace_summary(self, trace_id: str) -> dict[str, object]:
        raise NotImplementedError
