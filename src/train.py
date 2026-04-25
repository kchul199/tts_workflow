from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import torch
from services.tts.recipes.posttrain_reward_opt import PostTrainingRewardOptimizationRecipe
from services.tts.trainers.recipe_trainer import RecipeBasedTrainer
import hydra
from omegaconf import DictConfig
import numpy as np
import random

def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.backends.mps.is_available():
        torch.mps.manual_seed(seed)
    torch.backends.cudnn.deterministic = True

@hydra.main(version_base=None, config_path="../config", config_name="tts_train")
def train_hierarchical(cfg: DictConfig):
    set_seed(cfg.seed)
    device = torch.device("mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu")
    print(f"[Architect's Report] Flow-matching TTS 학습 가동 - 장치: {device}")
    recipe = PostTrainingRewardOptimizationRecipe(cfg.model, device=device)
    trainer = RecipeBasedTrainer(cfg=cfg, recipe=recipe, device=device)
    trainer.train()

if __name__ == "__main__":
    train_hierarchical()
