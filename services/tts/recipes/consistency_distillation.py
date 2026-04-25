from __future__ import annotations

from typing import Any, Dict, Optional

import torch
import torch.nn.functional as F
from torch import nn

from services.tts.generators.flow_matching_dit import FlowMatchingDiTGenerator
from services.tts.planners.transformer_conformer_planner import TransformerConformerPlanner
from services.tts.recipes.base import BaseTrainingRecipe


class ConsistencyDistillationRecipe(BaseTrainingRecipe):
    """
    Recipe for distilling a Flow-Matching model into a Consistency Model.
    Enables high-quality synthesis in 1 or 2 steps.
    """
    name = "consistency_distillation"

    def __init__(self, config: Any, device: torch.device):
        # BaseTrainingRecipe (ABC) doesn't have an __init__ that takes arguments
        self.config = config
        self.device = device
        self.ema_decay = float(getattr(config, "ema_decay", 0.999))

    def build_components(self) -> Dict[str, nn.Module]:
        planner = TransformerConformerPlanner(self.config, device=self.device)
        generator = FlowMatchingDiTGenerator(self.config, device=self.device)
        
        # We also need a target (EMA) model for consistency training
        target_generator = FlowMatchingDiTGenerator(self.config, device=self.device)
        target_generator.load_state_dict(generator.state_dict())
        for param in target_generator.parameters():
            param.requires_grad = False
            
        return {
            "planner": planner,
            "generator": generator,
            "target_generator": target_generator,
        }

    def build_optimizers(self, components: Dict[str, nn.Module]) -> Dict[str, Any]:
        optimizer = torch.optim.AdamW(
            list(components["planner"].parameters()) + list(components["generator"].parameters()),
            lr=float(getattr(self.config, "distill_lr", 5e-5)),
            betas=(0.9, 0.95),
            weight_decay=0.01,
        )
        return {"optimizer": optimizer}

    def compute_loss(
        self,
        components: Dict[str, nn.Module],
        batch: tuple,
        **kwargs
    ) -> Dict[str, torch.Tensor]:
        p, a, _, _ = batch
        p, a = p.to(self.device), a.to(self.device)
        
        generator = components["generator"]
        target_generator = components["target_generator"]
        
        # Consistency Loss Logic
        # 1. Sample two nearby timesteps t_n, t_n+1
        steps = 1000 # Discrete timesteps for distillation
        t_idx = torch.randint(0, steps - 1, (a.size(0),), device=self.device)
        t_current = t_idx.float() / steps
        t_next = (t_idx.float() + 1.0) / steps
        
        # 2. Add noise according to Flow-Matching trajectory
        target_latent = generator.flow_model.target_latent(a)
        noise = torch.randn_like(target_latent)
        
        x_current = (1.0 - t_current.view(-1, 1, 1)) * noise + t_current.view(-1, 1, 1) * target_latent
        x_next = (1.0 - t_next.view(-1, 1, 1)) * noise + t_next.view(-1, 1, 1) * target_latent
        
        # 3. Student predicts endpoint from x_next
        v_student = generator.forward_velocity(p, x_next, t_next.view(-1, 1, 1))
        f_student = x_next + (1.0 - t_next.view(-1, 1, 1)) * v_student # Pseudo-endpoint
        
        # 4. Teacher (Target) predicts endpoint from x_current
        with torch.no_grad():
            v_target = target_generator.forward_velocity(p, x_current, t_current.view(-1, 1, 1))
            f_target = x_current + (1.0 - t_current.view(-1, 1, 1)) * v_target
            
        consistency_loss = F.mse_loss(f_student, f_target)
        
        # Update Target Model via EMA
        self._update_ema(generator, target_generator)
        
        return {
            "loss": consistency_loss,
            "loss_terms": {"consistency_loss": consistency_loss.detach()}
        }

    def _update_ema(self, source: nn.Module, target: nn.Module):
        with torch.no_grad():
            for p_source, p_target in zip(source.parameters(), target.parameters()):
                p_target.data.mul_(self.ema_decay).add_(p_source.data, alpha=1 - self.ema_decay)

    def loss_terms(self) -> Dict[str, float]:
        return {
            "consistency_loss": 1.0,
        }
