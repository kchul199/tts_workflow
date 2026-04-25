from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

import yaml

from src.data import KO_PHONEME_TO_ID


def _collapse_whitespace(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def normalize_lexicon_key(text: str | None) -> str:
    return _collapse_whitespace(text).lower()


def looks_like_direct_phoneme_sequence(text: str | None) -> bool:
    normalized = _collapse_whitespace(text)
    if not normalized:
        return False
    allowed = set(KO_PHONEME_TO_ID.keys())
    return all(char in allowed or char.isspace() for char in normalized)


def load_phoneme_lexicon(path: str | Path | None) -> dict[str, str]:
    if not path:
        return {}
    lexicon_path = Path(path)
    if not lexicon_path.exists():
        return {}

    raw = yaml.safe_load(lexicon_path.read_text(encoding="utf-8")) or {}
    entries = raw.get("entries", raw) if isinstance(raw, dict) else {}
    resolved: dict[str, str] = {}
    if not isinstance(entries, dict):
        return resolved

    for key, value in entries.items():
        normalized_key = normalize_lexicon_key(key)
        normalized_value = _collapse_whitespace(value)
        if not normalized_key or not normalized_value:
            continue
        resolved[normalized_key] = normalized_value
    return resolved


def resolve_phoneme_override(
    raw_override: str | None,
    *,
    surface_text: str | None = None,
    lexicon: Optional[dict[str, str]] = None,
) -> tuple[str | None, str | None]:
    normalized_override = _collapse_whitespace(raw_override)
    if not normalized_override:
        return None, None

    if looks_like_direct_phoneme_sequence(normalized_override):
        return normalized_override, "direct"

    lexicon = lexicon or {}
    candidate_keys = []
    if normalized_override.lower().startswith("lexicon:"):
        candidate_keys.append(normalize_lexicon_key(normalized_override.split(":", 1)[1]))
    candidate_keys.append(normalize_lexicon_key(normalized_override))
    if surface_text:
        candidate_keys.append(normalize_lexicon_key(surface_text))

    seen = set()
    for key in candidate_keys:
        if not key or key in seen:
            continue
        seen.add(key)
        if key in lexicon:
            return lexicon[key], "lexicon"

    return normalized_override, "unresolved"
