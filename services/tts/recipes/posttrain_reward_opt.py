from __future__ import annotations

from typing import Any, Dict

import torch
from torch import optim
from services.tts.decoders.codec_decoder import CodecDecoder
from services.tts.frontends.korean_text_frontend import KoreanTextFrontend
from services.tts.generators.flow_matching_dit import FlowMatchingDiTGenerator
from services.tts.planners.transformer_conformer_planner import TransformerConformerPlanner
from services.tts.recipes.base import BaseTrainingRecipe
from services.tts.representations.codec_factorized_rep import CodecFactorizedRepresentation
from services.tts.samplers.offline_sampler import OfflineReducedStepSampler
from services.tts.speaker_encoders.learnable_speaker_encoder import LearnableSpeakerEncoder
from src.codec import CodecInterface


class PostTrainingRewardOptimizationRecipe(BaseTrainingRecipe):
    name = "posttrain_reward_opt"
    version = "v1"
    stage_name = "reward_optimization"

    def __init__(self, model_config, device: torch.device):
        self.model_config = model_config
        self.device = torch.device(device)

    def build_components(self) -> Dict[str, Any]:
        codec = CodecInterface(device=self.device)
        representation = CodecFactorizedRepresentation(codec=codec)
        planner = TransformerConformerPlanner(self.model_config, device=self.device)
        generator = FlowMatchingDiTGenerator(self.model_config, device=self.device)
        return {
            "frontend": KoreanTextFrontend(),
            "representation": representation,
            "planner": planner,
            "speaker_encoder": LearnableSpeakerEncoder(representation),
            "generator": generator,
            "decoder": CodecDecoder(representation),
            "sampler": OfflineReducedStepSampler(),
        }

    def build_optimizers(self, components: Dict[str, Any]) -> Dict[str, Any]:
        generator = components["generator"]
        planner = components["planner"]
        optimizer = optim.AdamW(
            list(generator.parameters()) + list(planner.parameters()),
            lr=1e-4,
            weight_decay=0.01,
        )
        return {"optimizer": optimizer}

    def loss_terms(self) -> Dict[str, float]:
        return {
            "cross_entropy": 1.0,
            "duration_loss": 0.2,
            "asr_intelligibility_reward": 1.0,
            "speaker_similarity_reward": 0.8,
            "style_adherence_reward": 0.2,
        }
