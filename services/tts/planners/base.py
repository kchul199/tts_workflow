from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from services.tts.types import SemanticPlan, SpeakerCondition, TextCondition, TraceContext


class BasePlanner(ABC):
    name = "base_planner"
    version = "v0"

    @abstractmethod
    def forward(
        self,
        text_condition: TextCondition,
        speaker_condition: Optional[SpeakerCondition] = None,
        trace: Optional[TraceContext] = None,
    ) -> SemanticPlan:
        """Build semantic and prosodic plan from text and optional speaker/style context."""
