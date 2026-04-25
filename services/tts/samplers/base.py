from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from services.tts.generators.base import BaseGenerator
from services.tts.types import (
    RuntimeProfileConfig,
    SemanticPlan,
    SpeakerCondition,
    SpeechRepresentation,
    TraceContext,
)


class BaseSampler(ABC):
    name = "base_sampler"
    version = "v0"

    @abstractmethod
    def generate(
        self,
        generator: BaseGenerator,
        plan: SemanticPlan,
        runtime_profile: RuntimeProfileConfig,
        speaker_condition: Optional[SpeakerCondition] = None,
        prompt_representation: Optional[SpeechRepresentation] = None,
        trace: Optional[TraceContext] = None,
    ) -> SpeechRepresentation:
        """Run generation strategy for a given runtime profile."""
