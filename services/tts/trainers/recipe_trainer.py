from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

import random
import torch
import wandb
from omegaconf import OmegaConf
from torch import nn
from torch.utils.data import DataLoader, Subset, random_split
from tqdm import tqdm

from services.tts.checkpoints import save_training_checkpoint
from services.tts.recipes.base import BaseTrainingRecipe
from src.data import KO_PHONEME_TO_ID, KoreanTTSDataset, collate_korean, parse_kss_transcript
from src.infer import KoreanTTSInfer


@dataclass
class RecipeBasedTrainer:
    cfg: Any
    recipe: BaseTrainingRecipe
    device: torch.device

    def build_dataloaders(self):
        transcript_dict = parse_kss_transcript(self.cfg.dataset.transcript_path)
        valid_transcript = {
            fid: text
            for fid, text in transcript_dict.items()
            if Path(self.cfg.dataset.token_dir, f"{fid}.npy").exists()
        }
        full_dataset = KoreanTTSDataset(self.cfg.dataset.token_dir, valid_transcript)
        max_samples = int(getattr(self.cfg.dataset, "max_samples", 0) or 0)
        if max_samples > 0 and len(full_dataset) > max_samples:
            rng = random.Random(int(getattr(self.cfg, "seed", 42)))
            indices = list(range(len(full_dataset)))
            rng.shuffle(indices)
            full_dataset = Subset(full_dataset, indices[:max_samples])
        train_size = len(full_dataset) - int(len(full_dataset) * self.cfg.train.val_ratio)
        train_size = max(1, train_size)
        train_dataset, val_dataset = random_split(
            full_dataset, [train_size, len(full_dataset) - train_size]
        )
        num_workers = int(getattr(self.cfg.train, "num_workers", 0))

        train_loader = DataLoader(
            train_dataset,
            batch_size=self.cfg.train.batch_size,
            shuffle=True,
            collate_fn=collate_korean,
            num_workers=num_workers,
        )
        val_loader = DataLoader(
            val_dataset,
            batch_size=self.cfg.train.batch_size,
            shuffle=False,
            collate_fn=collate_korean,
            num_workers=num_workers,
        )
        return train_loader, val_loader

    def _build_components(self) -> Dict[str, Any]:
        self.cfg.model.n_phonemes = len(KO_PHONEME_TO_ID)
        components = self.recipe.build_components()
        return components

    def train(self) -> None:
        components = self._build_components()
        planner = components["planner"]
        generator = components["generator"]
        optimizers = self.recipe.build_optimizers(components)
        optimizer = optimizers["optimizer"]
        criterion = nn.CrossEntropyLoss(label_smoothing=self.cfg.train.label_smoothing)
        use_amp = self.device.type == "cuda"
        scaler = torch.cuda.amp.GradScaler(enabled=use_amp)
        train_loader, _ = self.build_dataloaders()
        duration_loss_weight = float(getattr(self.cfg.model, "planner_duration_loss_weight", 0.2))
        wandb_mode = getattr(self.cfg.logging, "mode", "online")
        use_wandb = wandb_mode != "disabled"
        if use_wandb:
            wandb.init(project=self.cfg.logging.project_name, config=dict(self.cfg), mode=wandb_mode)
        max_steps_per_epoch = int(getattr(self.cfg.train, "max_steps_per_epoch", 0) or 0)
        trainable_parameters = [
            parameter
            for group in optimizer.param_groups
            for parameter in group["params"]
        ]

        for epoch in range(1, self.cfg.train.epochs + 1):
            planner.train()
            generator.train()
            total_loss = 0.0
            optimizer.zero_grad()
            executed_steps = 0
            loss_metrics = {}

            progress_bar = tqdm(train_loader, desc=f"Epoch {epoch}")
            for i, (p, a, text_lengths, audio_lengths) in enumerate(progress_bar):
                batch = (p, a, text_lengths, audio_lengths)
                with torch.autocast(device_type=self.device.type, enabled=use_amp):
                    # Use recipe's compute_loss instead of hardcoded generator call
                    training_output = self.recipe.compute_loss(components, batch)
                    
                    loss_metrics = {
                        key: float(value.item()) if hasattr(value, "item") else float(value)
                        for key, value in training_output.get("loss_terms", {}).items()
                    }
                    raw_loss = training_output["loss"]

                    # Planner duration loss (keep as core logic or move to recipe if needed)
                    planner_training_output = planner.duration_training_outputs(
                        text_tokens=p.to(self.device),
                        target_total_frames=audio_lengths.to(self.device),
                        token_mask=p.ne(0).to(self.device),
                    )
                    duration_loss = planner_training_output["loss"]
                    raw_loss = raw_loss + duration_loss_weight * duration_loss
                    loss_metrics["planner_duration_loss"] = float(duration_loss.item())
                    combined_loss = raw_loss / self.cfg.train.accumulation_steps

                if use_amp:
                    scaler.scale(combined_loss).backward()
                else:
                    combined_loss.backward()

                if (i + 1) % self.cfg.train.accumulation_steps == 0:
                    if use_amp:
                        scaler.unscale_(optimizer)
                        torch.nn.utils.clip_grad_norm_(trainable_parameters, 1.0)
                        scaler.step(optimizer)
                        scaler.update()
                    else:
                        torch.nn.utils.clip_grad_norm_(trainable_parameters, 1.0)
                        optimizer.step()
                    optimizer.zero_grad()
                    if self.device.type == "mps":
                        torch.mps.empty_cache()

                total_loss += combined_loss.item() * self.cfg.train.accumulation_steps
                executed_steps += 1
                progress_metrics = {
                    "loss": combined_loss.item() * self.cfg.train.accumulation_steps,
                }
                progress_metrics.update(loss_metrics)
                progress_bar.set_postfix(progress_metrics)
                if max_steps_per_epoch > 0 and (i + 1) >= max_steps_per_epoch:
                    break

            if executed_steps > 0 and executed_steps % self.cfg.train.accumulation_steps != 0:
                if use_amp:
                    scaler.unscale_(optimizer)
                    torch.nn.utils.clip_grad_norm_(trainable_parameters, 1.0)
                    scaler.step(optimizer)
                    scaler.update()
                else:
                    torch.nn.utils.clip_grad_norm_(trainable_parameters, 1.0)
                    optimizer.step()
                optimizer.zero_grad()

            if bool(getattr(self.cfg.logging, "enable_sample_generation", True)):
                self._log_epoch_sample(epoch, generator, planner, use_wandb=use_wandb)

            if epoch % self.cfg.train.checkpoint_interval == 0:
                save_training_checkpoint(
                    components={"planner": planner, "generator": generator},
                    output_dir=self.cfg.logging.checkpoint_dir,
                    epoch=epoch,
                    architecture_version=self.cfg.service.architecture_version,
                    metrics={"train_loss": total_loss / max(executed_steps, 1), **loss_metrics},
                    model_config=OmegaConf.to_container(self.cfg.model, resolve=True),
                )

            epoch_log = {"train/loss": total_loss / max(executed_steps, 1), "epoch": epoch}
            epoch_log.update({f"train/{key}": value for key, value in loss_metrics.items()})
            if use_wandb:
                wandb.log(epoch_log)

        if use_wandb:
            wandb.finish()

    def _log_epoch_sample(self, epoch: int, generator, planner, use_wandb: bool) -> None:
        print(f"\n[Architect] Epoch {epoch} 음성 샘플링 중...")
        generator.eval()
        planner.eval()
        temp_infer = KoreanTTSInfer(device=self.device.type, config=self.cfg)
        temp_infer.stack.generator.load_state_dict(generator.state_dict())
        temp_infer.stack.planner.load_state_dict(planner.state_dict())
        sample_path = f"sample_epoch_{epoch}.wav"
        temp_infer.generate(self.cfg.logging.sample_text, output_path=sample_path)
        if use_wandb:
            wandb.log({"Audio/sample": wandb.Audio(sample_path), "epoch": epoch})
        planner.train()
        generator.train()
