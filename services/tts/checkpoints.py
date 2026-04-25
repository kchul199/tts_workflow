from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Dict

import torch


CHECKPOINT_FORMAT_VERSION = "tts_component_bundle_v1"


def _sanitize_version(version: str) -> str:
    return version.replace(".", "_").replace("-", "_")


def build_checkpoint_stem(
    architecture_version: str,
    epoch: int,
    model_family: str = "flow_matching_tts",
) -> str:
    sanitized_version = _sanitize_version(architecture_version)
    return f"{model_family}_{sanitized_version}_epoch_{epoch:04d}"


def build_model_version(
    architecture_version: str,
    epoch: int,
    model_family: str = "flow_matching_tts",
) -> str:
    return build_checkpoint_stem(
        architecture_version=architecture_version,
        epoch=epoch,
        model_family=model_family,
    )


def save_training_checkpoint(
    components: Dict[str, Any],
    output_dir: str | Path,
    epoch: int,
    architecture_version: str,
    metrics: Dict[str, Any] | None = None,
    model_config: Dict[str, Any] | None = None,
    model_family: str = "flow_matching_tts",
) -> Dict[str, str]:
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    checkpoint_stem = build_checkpoint_stem(
        architecture_version=architecture_version,
        epoch=epoch,
        model_family=model_family,
    )
    checkpoint_path = output_path / f"{checkpoint_stem}.pth"
    metadata_path = output_path / f"{checkpoint_stem}.metadata.json"
    latest_candidate_path = output_path / "latest_candidate.pth"
    latest_metadata_path = output_path / "latest_candidate.metadata.json"

    component_states = {}
    for name, component in components.items():
        if not hasattr(component, "state_dict"):
            continue
        state = component.state_dict()
        if not state:
            continue
        component_states[name] = state

    payload = {
        "checkpoint_format": CHECKPOINT_FORMAT_VERSION,
        "architecture_version": architecture_version,
        "epoch": epoch,
        "model_family": model_family,
        "model_version": build_model_version(
            architecture_version=architecture_version,
            epoch=epoch,
            model_family=model_family,
        ),
        "model_config": model_config or {},
        "components": component_states,
        "metrics": metrics or {},
    }
    torch.save(payload, checkpoint_path)

    metadata = {
        "checkpoint_format": CHECKPOINT_FORMAT_VERSION,
        "checkpoint_path": str(checkpoint_path),
        "architecture_version": architecture_version,
        "epoch": epoch,
        "model_family": model_family,
        "model_version": payload["model_version"],
        "model_config": model_config or {},
        "components": sorted(component_states.keys()),
        "metrics": metrics or {},
    }
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")

    if latest_candidate_path.exists() or latest_candidate_path.is_symlink():
        latest_candidate_path.unlink()
    try:
        latest_candidate_path.symlink_to(checkpoint_path.name)
    except OSError:
        shutil.copy2(checkpoint_path, latest_candidate_path)

    if latest_metadata_path.exists() or latest_metadata_path.is_symlink():
        latest_metadata_path.unlink()
    try:
        latest_metadata_path.symlink_to(metadata_path.name)
    except OSError:
        shutil.copy2(metadata_path, latest_metadata_path)

    return {
        "checkpoint_path": str(checkpoint_path),
        "metadata_path": str(metadata_path),
        "latest_candidate_path": str(latest_candidate_path),
        "latest_metadata_path": str(latest_metadata_path),
        "model_version": payload["model_version"],
    }
