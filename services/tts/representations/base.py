from __future__ import annotations

from abc import ABC, abstractmethod

from services.tts.types import AudioBatch, SpeechRepresentation


class BaseSpeechRepEncoder(ABC):
    name = "base_speech_rep_encoder"
    version = "v0"
    representation_type = "unknown"

    @abstractmethod
    def encode(self, audio: AudioBatch) -> SpeechRepresentation:
        """Encode waveform into model-facing speech representation."""


class BaseSpeechRepDecoder(ABC):
    name = "base_speech_rep_decoder"
    version = "v0"
    representation_type = "unknown"

    @abstractmethod
    def decode(self, representation: SpeechRepresentation) -> AudioBatch:
        """Decode model representation back into waveform."""
