from __future__ import annotations

from typing import Optional

from services.tts.representations.base import BaseSpeechRepDecoder, BaseSpeechRepEncoder
from services.tts.types import AudioBatch, SpeechRepresentation
from src.codec import CodecInterface


class CodecFactorizedRepresentation(BaseSpeechRepEncoder, BaseSpeechRepDecoder):
    name = "factorized_codec_representation"
    version = "v1"
    representation_type = "factorized_codec"

    def __init__(self, codec: Optional[CodecInterface] = None):
        self.codec = codec or CodecInterface(device="cpu")

    def encode(self, audio: AudioBatch) -> SpeechRepresentation:
        tokens = self.codec.encode_audio(audio.waveform, audio.sample_rate)
        return SpeechRepresentation(
            values=tokens,
            sample_rate=self.codec.model.sample_rate,
            frame_rate=50.0,
            representation_type=self.representation_type,
            lengths=audio.lengths,
            tokenizer_version="tok_v1",
            metadata=dict(audio.metadata),
        )

    def decode(self, representation: SpeechRepresentation) -> AudioBatch:
        wav = self.codec.decode(representation.values)
        return AudioBatch(
            waveform=wav,
            sample_rate=representation.sample_rate,
            lengths=representation.lengths,
            metadata=dict(representation.metadata),
        )
