from __future__ import annotations

from typing import Optional

import torch

from services.tts.representations.base import BaseSpeechRepEncoder
from services.tts.speaker_encoders.base import BaseSpeakerEncoder
from services.tts.types import AudioBatch, SpeakerCondition, TextCondition


class LearnableSpeakerEncoder(BaseSpeakerEncoder):
    """
    Concrete stub that derives conditioning from prompt audio statistics.
    This preserves the interface and can later be replaced by a trainable encoder.
    """

    name = "learnable_speaker_encoder"
    version = "v1"

    def __init__(self, representation_encoder: BaseSpeechRepEncoder):
        self.representation_encoder = representation_encoder

    def encode(
        self, audio: AudioBatch, transcript: Optional[TextCondition] = None
    ) -> SpeakerCondition:
        prompt_representation = self.representation_encoder.encode(audio)
        values = prompt_representation.values.float()
        pooled = values.mean(dim=-1)
        embedding = pooled.mean(dim=1)
        style_embedding = pooled[:, : min(pooled.size(1), 4)].reshape(pooled.size(0), -1)
        metadata = dict(audio.metadata)
        if transcript is not None:
            metadata["transcript_text"] = transcript.text
        return SpeakerCondition(
            embedding=embedding,
            style_embedding=style_embedding,
            prompt_representation=prompt_representation,
            metadata=metadata,
        )
