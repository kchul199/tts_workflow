from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict


class BaseTrainingRecipe(ABC):
    name = "base_training_recipe"
    version = "v0"
    stage_name = "base"

    @abstractmethod
    def build_components(self) -> Dict[str, Any]:
        """Instantiate or wire the modules required by this recipe."""

    @abstractmethod
    def build_optimizers(self, components: Dict[str, Any]) -> Dict[str, Any]:
        """Return optimizer and scheduler objects for this recipe."""

    @abstractmethod
    def loss_terms(self) -> Dict[str, float]:
        """Return configured loss term weights for training and reporting."""
