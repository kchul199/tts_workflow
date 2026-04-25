from __future__ import annotations

import math
from typing import Optional

import torch
import torch.nn.functional as F
from torch import nn

from services.tts.generators.base import BaseGenerator
from services.tts.types import (
    SemanticPlan,
    SpeakerCondition,
    SpeechRepresentation,
    TraceContext,
)


def _sinusoidal_time_embedding(timesteps: torch.Tensor, dim: int) -> torch.Tensor:
    half_dim = dim // 2
    exponent = -math.log(10000.0) / max(half_dim - 1, 1)
    scales = torch.exp(torch.arange(half_dim, device=timesteps.device) * exponent)
    angles = timesteps.unsqueeze(-1) * scales
    emb = torch.cat([torch.sin(angles), torch.cos(angles)], dim=-1)
    if dim % 2 == 1:
        emb = F.pad(emb, (0, 1))
    return emb


class FlowMatchingBackbone(nn.Module):
    def __init__(self, config):
        super().__init__()
        self.hidden_size = int(getattr(config, "flow_hidden_size", getattr(config, "d_model", 512)))
        self.n_audio_tokens = int(getattr(config, "n_audio_tokens", 1024))
        self.n_codebooks = int(getattr(config, "n_codebooks", 8))
        self.max_positions = int(getattr(config, "flow_max_positions", 2048))
        self.speaker_feature_dim = int(getattr(config, "speaker_feature_dim", 1))

        self.text_embedding = nn.Embedding(int(getattr(config, "n_phonemes", 128)), self.hidden_size)
        self.frame_position_embedding = nn.Embedding(self.max_positions, self.hidden_size)
        self.text_position_embedding = nn.Embedding(self.max_positions, self.hidden_size)
        self.codebook_embeddings = nn.ModuleList(
            [nn.Embedding(self.n_audio_tokens, self.hidden_size) for _ in range(self.n_codebooks)]
        )
        self.speaker_projection = nn.Linear(self.speaker_feature_dim, self.hidden_size)
        self.prompt_projection = nn.Linear(self.hidden_size, self.hidden_size)
        self.time_mlp = nn.Sequential(
            nn.Linear(self.hidden_size, self.hidden_size * 4),
            nn.SiLU(),
            nn.Linear(self.hidden_size * 4, self.hidden_size),
        )
        self.condition_projection = nn.Sequential(
            nn.Linear(self.hidden_size * 4, self.hidden_size),
            nn.LayerNorm(self.hidden_size),
            nn.GELU(),
        )
        encoder_layer = nn.TransformerEncoderLayer(
            d_model=self.hidden_size,
            nhead=int(getattr(config, "flow_n_heads", getattr(config, "s2_heads", 8))),
            dim_feedforward=self.hidden_size * 4,
            dropout=float(getattr(config, "dropout", 0.1)),
            activation="gelu",
            batch_first=True,
            norm_first=True,
        )
        self.transformer = nn.TransformerEncoder(
            encoder_layer,
            num_layers=int(getattr(config, "flow_n_layers", getattr(config, "s2_layers", 6))),
        )
        self.velocity_head = nn.Linear(self.hidden_size, self.hidden_size)
        self.token_heads = nn.ModuleList(
            [nn.Linear(self.hidden_size, self.n_audio_tokens) for _ in range(self.n_codebooks)]
        )

    def _ensure_position_capacity(self, seq_len: int) -> None:
        if seq_len <= self.max_positions:
            return
        raise ValueError(
            f"Sequence length {seq_len} exceeds configured flow_max_positions={self.max_positions}."
        )

    def _speaker_features(
        self, speaker_embedding: Optional[torch.Tensor], batch_size: int, seq_len: int, device: torch.device
    ) -> torch.Tensor:
        if speaker_embedding is None:
            pooled = torch.zeros(batch_size, self.speaker_feature_dim, device=device)
        else:
            pooled = speaker_embedding.to(device=device, dtype=torch.float32)
            if pooled.dim() == 1:
                pooled = pooled.unsqueeze(-1)
            if pooled.size(-1) != self.speaker_feature_dim:
                pooled = pooled.mean(dim=-1, keepdim=True)
            if pooled.size(-1) < self.speaker_feature_dim:
                pooled = F.pad(pooled, (0, self.speaker_feature_dim - pooled.size(-1)))
            pooled = pooled[:, : self.speaker_feature_dim]
        return self.speaker_projection(pooled).unsqueeze(1).expand(-1, seq_len, -1)

    def _text_features(self, text_tokens: torch.Tensor) -> torch.Tensor:
        self._ensure_position_capacity(text_tokens.size(1))
        text_positions = torch.arange(text_tokens.size(1), device=text_tokens.device).unsqueeze(0)
        text_hidden = self.text_embedding(text_tokens) + self.text_position_embedding(text_positions)
        return text_hidden.mean(dim=1, keepdim=True)

    def _prompt_features(
        self,
        prompt_tokens: Optional[torch.Tensor],
        batch_size: int,
        seq_len: int,
        device: torch.device,
    ) -> torch.Tensor:
        if prompt_tokens is None:
            pooled_prompt = torch.zeros(batch_size, self.hidden_size, device=device)
        else:
            prompt_latent = self.target_latent(prompt_tokens.to(device))
            pooled_prompt = prompt_latent.mean(dim=1)
        return self.prompt_projection(pooled_prompt).unsqueeze(1).expand(-1, seq_len, -1)

    def target_latent(self, audio_tokens: torch.Tensor) -> torch.Tensor:
        self._ensure_position_capacity(audio_tokens.size(-1))
        codebook_latents = []
        for index, embedding in enumerate(self.codebook_embeddings):
            codebook_latents.append(embedding(audio_tokens[:, index, :]))
        stacked = torch.stack(codebook_latents, dim=1)
        return stacked.mean(dim=1)

    def logits_from_latent(self, latent: torch.Tensor) -> torch.Tensor:
        logits = [head(latent) for head in self.token_heads]
        return torch.stack(logits, dim=1)

    def forward_velocity(
        self,
        text_tokens: torch.Tensor,
        latent: torch.Tensor,
        timesteps: torch.Tensor,
        speaker_embedding: Optional[torch.Tensor] = None,
        prompt_tokens: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        batch_size, seq_len, _ = latent.shape
        self._ensure_position_capacity(seq_len)
        frame_positions = torch.arange(seq_len, device=latent.device).unsqueeze(0)
        text_context = self._text_features(text_tokens).expand(-1, seq_len, -1)
        speaker_context = self._speaker_features(speaker_embedding, batch_size, seq_len, latent.device)
        prompt_context = self._prompt_features(prompt_tokens, batch_size, seq_len, latent.device)
        time_context = self.time_mlp(
            _sinusoidal_time_embedding(timesteps.squeeze(-1).squeeze(-1), self.hidden_size)
        ).unsqueeze(1)
        hidden = latent + self.frame_position_embedding(frame_positions)
        hidden = hidden + self.condition_projection(
            torch.cat(
                [text_context, speaker_context, prompt_context, time_context.expand(-1, seq_len, -1)],
                dim=-1,
            )
        )
        hidden = self.transformer(hidden)
        return self.velocity_head(hidden)


class FlowMatchingDiTGenerator(nn.Module, BaseGenerator):
    name = "flow_matching_dit"
    version = "v2"

    def __init__(self, config, device: torch.device):
        super().__init__()
        self.device = torch.device(device)
        self.config = config
        self.flow_model = FlowMatchingBackbone(config).to(self.device)
        self.sample_rate = int(getattr(config, "sample_rate", 24000))
        self.frame_rate = float(getattr(config, "frame_rate", 50.0))
        self.representation_type = "factorized_codec"
        self.n_audio_tokens = int(getattr(config, "n_audio_tokens", 1024))
        self.n_codebooks = int(getattr(config, "n_codebooks", 8))
        self.duration_ratio = float(getattr(config, "duration_ratio", 6.0))
        self.flow_steps = int(getattr(config, "flow_steps", 24))
        self.aux_ce_weight = float(getattr(config, "flow_aux_ce_weight", 0.3))

    @property
    def model(self) -> nn.Module:
        return self.flow_model

    @model.setter
    def model(self, model: nn.Module) -> None:
        self.flow_model = model.to(self.device)

    def _speaker_embedding(self, speaker_condition: Optional[SpeakerCondition]) -> Optional[torch.Tensor]:
        if speaker_condition is None or speaker_condition.embedding is None:
            return None
        embedding = speaker_condition.embedding
        if not torch.is_tensor(embedding):
            embedding = torch.as_tensor(embedding, dtype=torch.float32, device=self.device)
        return embedding.to(self.device, dtype=torch.float32)

    def _resolve_target_length(
        self,
        text_tokens: torch.Tensor,
        prompt_representation: Optional[SpeechRepresentation],
        plan: SemanticPlan,
    ) -> int:
        max_len = int(plan.metadata.get("max_len", 300))
        predicted_total_frames = plan.metadata.get("predicted_total_frames")
        if isinstance(predicted_total_frames, list):
            predicted_total_frames = predicted_total_frames[0] if predicted_total_frames else None
        if predicted_total_frames is not None:
            return min(max(1, int(predicted_total_frames)), max_len)
        if prompt_representation is not None and prompt_representation.values is not None:
            return min(int(prompt_representation.values.size(-1)), max_len)
        estimated = max(10, int(text_tokens.size(1) * self.duration_ratio))
        return min(estimated, max_len)

    def estimate_num_frames(
        self,
        plan: SemanticPlan,
        prompt_representation: Optional[SpeechRepresentation] = None,
    ) -> int:
        return self._resolve_target_length(plan.content.to(self.device), prompt_representation, plan)

    def forward_training(
        self,
        text_tokens: torch.Tensor,
        audio_tokens: torch.Tensor,
        speaker_embedding: Optional[torch.Tensor] = None,
    ):
        text_tokens = text_tokens.to(self.device)
        audio_tokens = audio_tokens.to(self.device)
        target_latent = self.flow_model.target_latent(audio_tokens)
        noise = torch.randn_like(target_latent)
        timesteps = torch.rand(audio_tokens.size(0), 1, 1, device=self.device)
        mixed_latent = (1.0 - timesteps) * noise + timesteps * target_latent
        target_velocity = target_latent - noise
        predicted_velocity = self.flow_model.forward_velocity(
            text_tokens,
            mixed_latent,
            timesteps,
            speaker_embedding=speaker_embedding,
            prompt_tokens=None,
        )
        flow_loss = F.mse_loss(predicted_velocity, target_velocity)
        reconstructed_latent = mixed_latent + (1.0 - timesteps) * predicted_velocity
        token_logits = self.flow_model.logits_from_latent(reconstructed_latent)
        aux_ce_loss = sum(
            F.cross_entropy(
                token_logits[:, codebook_index, :, :].reshape(-1, self.n_audio_tokens),
                audio_tokens[:, codebook_index, :].reshape(-1),
            )
            for codebook_index in range(self.n_codebooks)
        ) / self.n_codebooks
        total_loss = flow_loss + self.aux_ce_weight * aux_ce_loss
        return {
            "loss": total_loss,
            "loss_terms": {
                "flow_matching_loss": flow_loss.detach(),
                "aux_cross_entropy_loss": aux_ce_loss.detach(),
            },
            "token_logits": token_logits.detach(),
        }

    def forward_velocity(
        self,
        text_tokens: torch.Tensor,
        latent: torch.Tensor,
        timesteps: torch.Tensor,
        speaker_embedding: Optional[torch.Tensor] = None,
        prompt_tokens: Optional[torch.Tensor] = None,
        trace: Optional[TraceContext] = None,
    ) -> torch.Tensor:
        """
        Expose forward velocity prediction for external samplers (e.g. Heun, Midpoint).
        """
        return self.flow_model.forward_velocity(
            text_tokens.to(self.device),
            latent.to(self.device),
            timesteps.to(self.device),
            speaker_embedding=speaker_embedding.to(self.device) if speaker_embedding is not None else None,
            prompt_tokens=prompt_tokens.to(self.device) if prompt_tokens is not None else None,
        )

    @torch.no_grad()
    def forward(
        self,
        plan: SemanticPlan,
        speaker_condition: Optional[SpeakerCondition] = None,
        prompt_representation: Optional[SpeechRepresentation] = None,
        trace: Optional[TraceContext] = None,
    ) -> SpeechRepresentation:
        # If a custom sampler is used in the stack, this forward might be bypassed
        # or it can act as a default Euler implementation.
        text_tokens = plan.content.to(self.device)
        batch_size = text_tokens.size(0)
        target_len = self._resolve_target_length(text_tokens, prompt_representation, plan)
        steps = int(plan.metadata.get("sampler_steps", self.flow_steps))
        speaker_embedding = self._speaker_embedding(speaker_condition)
        prompt_tokens = None
        if prompt_representation is not None and prompt_representation.values is not None:
            prompt_tokens = prompt_representation.values.to(self.device)

        latent = torch.randn(
            batch_size,
            target_len,
            self.flow_model.hidden_size,
            device=self.device,
        )
        
        # Default Euler implementation for internal forward
        dt = 1.0 / max(steps, 1)
        for i in range(steps):
            t = i / steps
            timesteps = torch.full((batch_size, 1, 1), t, device=self.device)
            velocity = self.forward_velocity(
                text_tokens,
                latent,
                timesteps,
                speaker_embedding=speaker_embedding,
                prompt_tokens=prompt_tokens,
            )
            latent = latent + velocity * dt

        token_logits = self.flow_model.logits_from_latent(latent)
        tokens = torch.argmax(token_logits, dim=-1)
        metadata = dict(plan.metadata)
        metadata["generator_version"] = self.version
        metadata["flow_steps"] = steps
        if trace is not None:
            metadata["trace_id"] = trace.trace_id
        return SpeechRepresentation(
            values=tokens,
            sample_rate=self.sample_rate,
            frame_rate=self.frame_rate,
            representation_type=self.representation_type,
            tokenizer_version="tok_v2_flow_matching",
            metadata=metadata,
        )
