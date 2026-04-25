from __future__ import annotations

import re
from typing import Any, Dict, Optional

import torch
from jamo import h2j, j2hcj

from services.tts.frontends.base import BaseTextFrontend
from services.tts.types import TextCondition
from src.data import KO_PHONEME_TO_ID


from services.tts.frontends.korean_linguistics import preprocess_korean_text_to_jamo

class KoreanTextFrontend(BaseTextFrontend):
    name = "korean_dual_path_frontend"
    version = "v3"

    def _encode_jamo_string(self, jamo_text: str) -> torch.LongTensor:
        token_ids = [KO_PHONEME_TO_ID[p] for p in jamo_text if p in KO_PHONEME_TO_ID]
        token_ids.append(KO_PHONEME_TO_ID["EOS"])
        return torch.LongTensor([token_ids])

    def encode(self, text: str, metadata: Optional[Dict[str, Any]] = None) -> TextCondition:
        metadata = metadata or {}
        
        # 1. Cleaning
        raw_text = text.strip()
        
        # 2. Unified Advanced Preprocessing (Normalization + G2P + Jamo)
        jamo_str = preprocess_korean_text_to_jamo(raw_text)
        
        # 3. Handle Phoneme Override
        phoneme_override = metadata.get("phoneme_override")
        if phoneme_override:
            override_text = re.sub(r"\s+", " ", str(phoneme_override)).strip()
            tokens = self._encode_jamo_string(override_text)
            metadata = dict(metadata)
            metadata["phoneme_override_applied"] = True
        else:
            tokens = self._encode_jamo_string(jamo_str)

        token_mask = torch.ones_like(tokens, dtype=torch.bool)
        
        # Handle SSML metadata (rate scale)
        rate_scale = float(metadata.get("rate", 1.0))
        metadata["rate_scale"] = rate_scale
        
        return TextCondition(
            text=jamo_str, # Return the processed jamo string for transparency
            language="ko",
            tokens=tokens,
            token_mask=token_mask,
            metadata=metadata,
        )
