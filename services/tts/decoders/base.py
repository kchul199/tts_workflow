from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from services.tts.types import AudioBatch, SpeechRepresentation, TraceContext


class BaseWaveformDecoder(ABC):
    name = "base_waveform_decoder"
    version = "v0"

    @abstractmethod
    def decode(
        self, representation: SpeechRepresentation, trace: Optional[TraceContext] = None
    ) -> AudioBatch:
        """Decode acoustic representation into waveform."""
