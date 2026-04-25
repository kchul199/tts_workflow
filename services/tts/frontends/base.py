from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, Iterable, List, Optional

from services.tts.types import TextCondition


class BaseTextFrontend(ABC):
    name = "base_text_frontend"
    version = "v0"

    @abstractmethod
    def encode(self, text: str, metadata: Optional[Dict[str, Any]] = None) -> TextCondition:
        """Convert raw text into normalized and tokenized text conditioning."""

    def batch_encode(
        self, texts: Iterable[str], metadata: Optional[Dict[str, Any]] = None
    ) -> List[TextCondition]:
        return [self.encode(text, metadata=metadata) for text in texts]
