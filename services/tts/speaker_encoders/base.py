from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from services.tts.types import AudioBatch, SpeakerCondition, TextCondition


class BaseSpeakerEncoder(ABC):
    name = "base_speaker_encoder"
    version = "v0"

    @abstractmethod
    def encode(
        self, audio: AudioBatch, transcript: Optional[TextCondition] = None
    ) -> SpeakerCondition:
        """Extract speaker/style/prosody conditioning from reference prompt."""
