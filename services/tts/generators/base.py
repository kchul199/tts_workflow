from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict, Optional

from services.tts.types import (
    SemanticPlan,
    SpeakerCondition,
    SpeechRepresentation,
    TraceContext,
)


class BaseGenerator(ABC):
    name = "base_generator"
    version = "v0"

    @abstractmethod
    def forward(
        self,
        plan: SemanticPlan,
        speaker_condition: Optional[SpeakerCondition] = None,
        prompt_representation: Optional[SpeechRepresentation] = None,
        trace: Optional[TraceContext] = None,
    ) -> SpeechRepresentation:
        """Generate acoustic representation from semantic plan and conditions."""

    def training_losses(self, outputs: SpeechRepresentation, targets: SpeechRepresentation) -> Dict[str, float]:
        """Return recipe-level loss terms when generator-specific metrics are needed."""
        return {}
