import os
from pathlib import Path
import sys
from typing import Any, Dict, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import torch

from services.tts.types import TraceContext
from src.tts_stack import (
    audio_batch_to_bytes,
    audio_batch_to_pcm16_bytes,
    build_tts_stack,
    save_audio_batch,
)

class KoreanTTSInfer:
    """Adapter-based inference entrypoint aligned with the new TTS stack interfaces."""

    def __init__(self, model_path=None, device=None, config=None):
        self.device = torch.device(device) if device else torch.device(
            "mps" if torch.backends.mps.is_available() else "cpu"
        )
        self.cfg = config
        self.stack = build_tts_stack(model_path=model_path, device=self.device, config=config)

    @torch.no_grad()
    def synthesize(
        self,
        text: str,
        reference_wav: Optional[str] = None,
        runtime_profile: str = "base",
        max_len: int = 300,
        trace_id: Optional[str] = None,
        text_metadata: Optional[Dict[str, Any]] = None,
    ):
        trace = None
        if trace_id:
            trace = TraceContext(trace_id=trace_id, request_id=trace_id)
        return self.stack.synthesize(
            text=text,
            reference_wav=reference_wav if reference_wav and os.path.exists(reference_wav) else None,
            runtime_profile_name=runtime_profile,
            max_len=max_len,
            trace=trace,
            text_metadata=text_metadata,
        )

    @property
    def model(self):
        return self.stack.generator.model

    @model.setter
    def model(self, model):
        self.stack.generator.model = model

    @torch.no_grad()
    def generate(
        self,
        text,
        reference_wav=None,
        output_path="ko_output.wav",
        max_len=300,
        runtime_profile="base",
        trace_id: Optional[str] = None,
        text_metadata: Optional[Dict[str, Any]] = None,
    ):
        audio = self.synthesize(
            text=text,
            reference_wav=reference_wav,
            runtime_profile=runtime_profile,
            max_len=max_len,
            trace_id=trace_id,
            text_metadata=text_metadata,
        )
        save_audio_batch(audio, output_path, output_format="wav")
        print(f"[Architect] 고품질 음성 생성 완료: {output_path}")
        return output_path

    @torch.no_grad()
    def generate_bytes(
        self,
        text,
        reference_wav=None,
        runtime_profile="base",
        max_len=300,
        trace_id: Optional[str] = None,
        text_metadata: Optional[Dict[str, Any]] = None,
    ) -> bytes:
        audio = self.synthesize(
            text=text,
            reference_wav=reference_wav,
            runtime_profile=runtime_profile,
            max_len=max_len,
            trace_id=trace_id,
            text_metadata=text_metadata,
        )
        return audio_batch_to_bytes(audio, output_format="wav")

    @torch.no_grad()
    def generate_stream(
        self,
        text,
        reference_wav=None,
        runtime_profile="base",
        max_len=300,
        chunk_size=4096,
        output_format="wav",
        trace_id: Optional[str] = None,
        text_metadata: Optional[Dict[str, Any]] = None,
    ):
        trace = None
        if trace_id:
            trace = TraceContext(trace_id=trace_id, request_id=trace_id)

        if runtime_profile == "streaming" or output_format == "pcm16":
            for audio_chunk in self.stack.stream_synthesize(
                text=text,
                reference_wav=reference_wav if reference_wav and os.path.exists(reference_wav) else None,
                runtime_profile_name=runtime_profile,
                max_len=max_len,
                trace=trace,
                text_metadata=text_metadata,
            ):
                if output_format == "pcm16":
                    yield audio_batch_to_pcm16_bytes(audio_chunk)
                else:
                    chunk_bytes = audio_batch_to_bytes(audio_chunk, output_format="wav")
                    for start in range(0, len(chunk_bytes), chunk_size):
                        yield chunk_bytes[start : start + chunk_size]
            return

        audio_bytes = self.generate_bytes(
            text=text,
            reference_wav=reference_wav,
            runtime_profile=runtime_profile,
            max_len=max_len,
            trace_id=trace_id,
            text_metadata=text_metadata,
        )
        for start in range(0, len(audio_bytes), chunk_size):
            yield audio_bytes[start : start + chunk_size]

if __name__ == "__main__":
    infer = KoreanTTSInfer(model_path=None)
    infer.generate("계층적 모델의 선명한 소리를 들어보세요.")
