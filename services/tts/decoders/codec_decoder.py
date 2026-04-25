from __future__ import annotations

from typing import Optional

from services.tts.decoders.base import BaseWaveformDecoder
from services.tts.representations.base import BaseSpeechRepDecoder
from services.tts.types import AudioBatch, SpeechRepresentation, TraceContext


class CodecDecoder(BaseWaveformDecoder):
    name = "codec_decoder"
    version = "v1"

    def __init__(self, representation_decoder: BaseSpeechRepDecoder):
        self.representation_decoder = representation_decoder

    def decode(
        self, representation: SpeechRepresentation, trace: Optional[TraceContext] = None
    ) -> AudioBatch:
        audio = self.representation_decoder.decode(representation)
        if trace is not None:
            audio.metadata["trace_id"] = trace.trace_id
        return audio
