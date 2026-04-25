from __future__ import annotations

from typing import Optional

import torch

from services.tts.generators.base import BaseGenerator
from services.tts.samplers.base import BaseSampler
from services.tts.types import (
    RuntimeProfileConfig,
    SemanticPlan,
    SpeakerCondition,
    SpeechRepresentation,
    TraceContext,
)


class OfflineReducedStepSampler(BaseSampler):
    name = "offline_reduced_step_sampler"
    version = "v2"

    def generate(
        self,
        generator: BaseGenerator,
        plan: SemanticPlan,
        runtime_profile: RuntimeProfileConfig,
        speaker_condition: Optional[SpeakerCondition] = None,
        prompt_representation: Optional[SpeechRepresentation] = None,
        trace: Optional[TraceContext] = None,
    ) -> SpeechRepresentation:
        steps = int(plan.metadata.get("sampler_steps", runtime_profile.sampler_steps or 24))
        solver = plan.metadata.get("solver", runtime_profile.sampler_name or "euler")
        
        device = getattr(generator, "device", torch.device("cpu"))
        text_tokens = plan.content.to(device)
        batch_size = text_tokens.size(0)
        
        # Generator must expose forward_velocity for custom samplers
        if not hasattr(generator, "forward_velocity"):
            return generator.forward(
                plan,
                speaker_condition=speaker_condition,
                prompt_representation=prompt_representation,
                trace=trace,
            )

        target_len = generator.estimate_num_frames(plan, prompt_representation)
        speaker_embedding = generator._speaker_embedding(speaker_condition) if hasattr(generator, "_speaker_embedding") else None
        prompt_tokens = prompt_representation.values.to(device) if prompt_representation and prompt_representation.values is not None else None

        latent = torch.randn(
            batch_size,
            target_len,
            generator.flow_model.hidden_size,
            device=device,
        )

        dt = 1.0 / steps
        for i in range(steps):
            t = i / steps
            timesteps = torch.full((batch_size, 1, 1), t, device=device)
            
            if solver == "heun" and i < steps - 1:
                # Heun's method (Predictor-Corrector)
                v1 = generator.forward_velocity(text_tokens, latent, timesteps, speaker_embedding, prompt_tokens)
                latent_next = latent + v1 * dt
                t_next = (i + 1) / steps
                timesteps_next = torch.full((batch_size, 1, 1), t_next, device=device)
                v2 = generator.forward_velocity(text_tokens, latent_next, timesteps_next, speaker_embedding, prompt_tokens)
                latent = latent + 0.5 * (v1 + v2) * dt
            elif solver == "midpoint" and i < steps - 1:
                # Midpoint method
                v1 = generator.forward_velocity(text_tokens, latent, timesteps, speaker_embedding, prompt_tokens)
                t_mid = t + 0.5 * dt
                timesteps_mid = torch.full((batch_size, 1, 1), t_mid, device=device)
                latent_mid = latent + v1 * 0.5 * dt
                v_mid = generator.forward_velocity(text_tokens, latent_mid, timesteps_mid, speaker_embedding, prompt_tokens)
                latent = latent + v_mid * dt
            else:
                # Euler method (Default)
                v = generator.forward_velocity(text_tokens, latent, timesteps, speaker_embedding, prompt_tokens)
                latent = latent + v * dt

        token_logits = generator.flow_model.logits_from_latent(latent)
        tokens = torch.argmax(token_logits, dim=-1)
        
        metadata = dict(plan.metadata)
        metadata["sampler_version"] = self.version
        metadata["solver_used"] = solver
        metadata["steps_used"] = steps
        
        return SpeechRepresentation(
            values=tokens,
            sample_rate=generator.sample_rate,
            frame_rate=generator.frame_rate,
            representation_type=generator.representation_type,
            tokenizer_version="tok_v2_flow_matching",
            metadata=metadata,
        )
