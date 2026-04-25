from __future__ import annotations

from typing import Optional
from collections import OrderedDict

import torch
import torch.nn.functional as F
from torch import nn

from services.tts.planners.base import BasePlanner
from services.tts.types import SemanticPlan, SpeakerCondition, TextCondition, TraceContext


class TransformerConformerPlanner(nn.Module, BasePlanner):
    """
    Trainable semantic/prosody planner with a learned total-frame head.
    Supports LRU caching for high-performance and stable inference.
    """

    name = "transformer_conformer_planner"
    version = "v3"

    def __init__(self, config=None, device: Optional[torch.device] = None):
        super().__init__()
        hidden_size = int(getattr(config, "planner_hidden_size", getattr(config, "d_model", 512)))
        n_heads = int(getattr(config, "planner_n_heads", getattr(config, "s1_heads", 8)))
        n_layers = int(getattr(config, "planner_n_layers", 4))
        dropout = float(getattr(config, "planner_dropout", getattr(config, "dropout", 0.1)))
        n_phonemes = int(getattr(config, "n_phonemes", 128))
        max_positions = int(getattr(config, "planner_max_positions", 1024))
        self.min_total_frames = float(getattr(config, "planner_min_total_frames", 10.0))
        self.max_total_frames = float(getattr(config, "planner_max_total_frames", 600.0))
        self.speaker_feature_dim = int(getattr(config, "speaker_feature_dim", 1))
        self.device = torch.device(device) if device is not None else None

        self.text_embedding = nn.Embedding(n_phonemes, hidden_size)
        self.position_embedding = nn.Embedding(max_positions, hidden_size)
        encoder_layer = nn.TransformerEncoderLayer(
            d_model=hidden_size,
            nhead=n_heads,
            dim_feedforward=hidden_size * 4,
            dropout=dropout,
            activation="gelu",
            batch_first=True,
            norm_first=True,
        )
        self.encoder = nn.TransformerEncoder(encoder_layer, num_layers=n_layers)
        self.speaker_projection = nn.Linear(self.speaker_feature_dim, hidden_size)
        self.total_frame_head = nn.Sequential(
            nn.Linear(hidden_size * 2, hidden_size),
            nn.GELU(),
            nn.Linear(hidden_size, 1),
        )
        self.token_duration_head = nn.Linear(hidden_size, 1)

        # LRU Cache settings
        self.max_cache_size = int(getattr(config, "planner_max_cache_size", 1000))
        self._cache = OrderedDict() 

        if self.device is not None:
            self.to(self.device)

    def clear_cache(self):
        self._cache.clear()

    def _build_mask(
        self,
        text_tokens: torch.Tensor,
        token_mask: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        if token_mask is not None:
            return token_mask.bool()
        return text_tokens.ne(0)

    def _speaker_context(
        self,
        speaker_condition: Optional[SpeakerCondition],
        batch_size: int,
        device: torch.device,
    ) -> torch.Tensor:
        if speaker_condition is None or speaker_condition.embedding is None:
            embedding = torch.zeros(batch_size, self.speaker_feature_dim, device=device)
        else:
            embedding = speaker_condition.embedding
            if not torch.is_tensor(embedding):
                embedding = torch.as_tensor(embedding, dtype=torch.float32, device=device)
            embedding = embedding.to(device=device, dtype=torch.float32)
            if embedding.dim() == 1:
                embedding = embedding.unsqueeze(-1)
            if embedding.size(-1) != self.speaker_feature_dim:
                embedding = embedding.mean(dim=-1, keepdim=True)
            if embedding.size(-1) < self.speaker_feature_dim:
                embedding = F.pad(embedding, (0, self.speaker_feature_dim - embedding.size(-1)))
            embedding = embedding[:, : self.speaker_feature_dim]
        return self.speaker_projection(embedding)

    def _encode(
        self,
        text_tokens: torch.Tensor,
        token_mask: Optional[torch.Tensor] = None,
        speaker_condition: Optional[SpeakerCondition] = None,
        use_cache: bool = True,
    ) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        device = next(self.parameters()).device
        text_tokens = text_tokens.to(device)

        # LRU Cache Logic
        cache_key = None
        if use_cache:
            speaker_id = "none"
            if speaker_condition and speaker_condition.metadata:
                speaker_id = str(speaker_condition.metadata.get("speaker_id", "none"))
            cache_key = (text_tokens.cpu().numpy().tobytes(), speaker_id)
            
            if cache_key in self._cache:
                self._cache.move_to_end(cache_key)
                return self._cache[cache_key]

        if token_mask is not None:
            token_mask = token_mask.to(device)
        token_mask = self._build_mask(text_tokens, token_mask)
        seq_len = text_tokens.size(1)
        if seq_len > self.position_embedding.num_embeddings:
            raise ValueError(
                f"Token length {seq_len} exceeds planner_max_positions={self.position_embedding.num_embeddings}."
            )

        positions = torch.arange(seq_len, device=device).unsqueeze(0)
        hidden = self.text_embedding(text_tokens) + self.position_embedding(positions)
        hidden = self.encoder(hidden, src_key_padding_mask=~token_mask)

        masked_hidden = hidden * token_mask.unsqueeze(-1)
        pooled = masked_hidden.sum(dim=1) / token_mask.sum(dim=1, keepdim=True).clamp_min(1)
        speaker_context = self._speaker_context(speaker_condition, text_tokens.size(0), device)
        total_frames = F.softplus(self.total_frame_head(torch.cat([pooled, speaker_context], dim=-1))).squeeze(-1)
        total_frames = (total_frames + self.min_total_frames).clamp(max=self.max_total_frames)

        token_logits = self.token_duration_head(hidden).squeeze(-1)
        token_logits = token_logits.masked_fill(~token_mask, -1e9)
        token_weights = torch.softmax(token_logits, dim=-1)
        token_durations = torch.round(token_weights * total_frames.unsqueeze(-1)).long()
        token_durations = token_durations * token_mask.long()

        empty_rows = token_durations.sum(dim=-1) <= 0
        if bool(empty_rows.any()):
            token_durations[empty_rows, 0] = 1
        
        result = (hidden, token_durations, total_frames)
        
        # Store in LRU cache
        if use_cache and cache_key is not None:
            self._cache[cache_key] = result
            if len(self._cache) > self.max_cache_size:
                self._cache.popitem(last=False)
        return result

    def predict_total_frames(
        self,
        text_tokens: torch.Tensor,
        token_mask: Optional[torch.Tensor] = None,
        speaker_condition: Optional[SpeakerCondition] = None,
    ) -> torch.Tensor:
        _, _, total_frames = self._encode(
            text_tokens=text_tokens,
            token_mask=token_mask,
            speaker_condition=speaker_condition,
        )
        return total_frames

    def duration_training_outputs(
        self,
        text_tokens: torch.Tensor,
        target_total_frames: torch.Tensor,
        token_mask: Optional[torch.Tensor] = None,
        speaker_condition: Optional[SpeakerCondition] = None,
    ) -> dict:
        predicted_total_frames = self.predict_total_frames(
            text_tokens=text_tokens,
            token_mask=token_mask,
            speaker_condition=speaker_condition,
        )
        target_total_frames = target_total_frames.to(text_tokens.device, dtype=torch.float32)
        duration_loss = F.smooth_l1_loss(predicted_total_frames, target_total_frames)
        return {
            "loss": duration_loss,
            "predicted_total_frames": predicted_total_frames.detach(),
        }

    def forward(
        self,
        text_condition: TextCondition,
        speaker_condition: Optional[SpeakerCondition] = None,
        trace: Optional[TraceContext] = None,
    ) -> SemanticPlan:
        content = text_condition.tokens
        token_mask = self._build_mask(content, text_condition.token_mask)
        rate_scale = float(text_condition.metadata.get("rate_scale", 1.0))
        _, durations, total_frames = self._encode(
            text_tokens=content,
            token_mask=token_mask,
            speaker_condition=speaker_condition,
        )

        if abs(rate_scale - 1.0) > 1e-6:
            total_frames = total_frames / max(rate_scale, 0.1)
            durations = torch.round(durations.float() / max(rate_scale, 0.1)).long()

        prosody = None
        if speaker_condition and speaker_condition.style_embedding is not None:
            prosody = speaker_condition.style_embedding
        
        metadata = dict(text_condition.metadata)
        if trace is not None:
            metadata["trace_id"] = trace.trace_id
        metadata["planner_version"] = self.version
        metadata["planner_handled_rate"] = True

        if total_frames.numel() == 1:
            metadata["predicted_total_frames"] = int(round(float(total_frames.item())))
        else:
            metadata["predicted_total_frames"] = [int(round(float(value))) for value in total_frames.tolist()]
        return SemanticPlan(content=content, prosody=prosody, durations=durations, metadata=metadata)
