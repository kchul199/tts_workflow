#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import jsonschema
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.evaluate import evaluate_model
from src.validator import validate_model_semantics


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def resolve_model_identity(
    checkpoint_path: Path,
    architecture_version: str | None = None,
    model_version: str | None = None,
) -> tuple[str, str]:
    metadata_candidates = [
        checkpoint_path.with_suffix(".metadata.json"),
        checkpoint_path.parent / f"{checkpoint_path.stem}.metadata.json",
        checkpoint_path.parent / "latest_candidate.metadata.json",
    ]
    metadata = None
    for candidate in metadata_candidates:
        if candidate.exists():
            metadata = load_json(candidate)
            break

    if metadata is None:
        payload = torch.load(checkpoint_path, map_location="cpu")
        if isinstance(payload, dict):
            metadata = payload
        else:
            metadata = {}

    resolved_architecture = architecture_version or metadata.get("architecture_version") or "v1.0.0"
    resolved_model = model_version or metadata.get("model_version") or checkpoint_path.stem
    return resolved_architecture, resolved_model


def get_metric_threshold(
    gate_spec: dict[str, Any],
    section_name: str,
    metric_name: str,
    default: float,
) -> float:
    for rule in gate_spec.get("metrics", {}).get(section_name, []):
        if rule.get("name") == metric_name:
            return float(rule.get("threshold", default))
    return default


def run_smoke_gate(
    checkpoint_path: Path,
    output_dir: Path,
    model_version: str,
    port: int,
    text: str,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        str(ROOT / "scripts" / "run_tts_e2e_smoke.py"),
        "--port",
        str(port),
        "--checkpoint-path",
        str(checkpoint_path),
        "--model-version",
        model_version,
        "--output-dir",
        str(output_dir.relative_to(ROOT)),
        "--text",
        text,
    ]
    subprocess.run(cmd, cwd=ROOT, check=True)
    return load_json(output_dir / "summary.json")


def build_metric_sections(
    acoustic_report: dict[str, Any] | None,
    semantic_report: dict[str, Any] | None,
    smoke_report: dict[str, Any] | None,
) -> dict[str, dict[str, Any]]:
    offline = {}
    runtime = {}
    stability = {}

    if acoustic_report:
        offline["mcd_like"] = acoustic_report.get("metrics", {}).get("avg_mcd_like")
        offline["speaker_similarity"] = acoustic_report.get("metrics", {}).get("avg_speaker_similarity")
    if semantic_report and semantic_report.get("status") != "unavailable":
        offline["cer"] = semantic_report.get("avg_cer")
        offline["wer"] = semantic_report.get("avg_wer")

    if smoke_report:
        health = smoke_report.get("health", {})
        runtime["health_ready"] = 1 if health.get("status") == "healthy" else 0
        runtime["sync_trace_event_count"] = (smoke_report.get("sync") or {}).get("trace_event_count")
        runtime["stream_trace_event_count"] = (smoke_report.get("stream") or {}).get("trace_event_count")
        runtime["stream_byte_length"] = (smoke_report.get("stream") or {}).get("byte_length")
        runtime["sync_latency_ms"] = (smoke_report.get("sync") or {}).get("response", {}).get("latency_ms")

        stability["e2e_smoke_pass"] = 1 if smoke_report.get("status") == "passed" else 0
        stability["trace_lookup_pass"] = 1 if (
            (smoke_report.get("sync") or {}).get("trace_event_count", 0) >= 1
            and (smoke_report.get("stream") or {}).get("trace_event_count", 0) >= 1
        ) else 0

    return {
        "offline": offline,
        "runtime": runtime,
        "stability": stability,
    }


def evaluate_metric_rule(rule: dict[str, Any], actual: Any) -> dict[str, Any]:
    if actual is None:
        return {
            "name": rule["name"],
            "required": rule["required"],
            "status": "unavailable",
            "actual": None,
            "threshold": rule["threshold"],
            "direction": rule["direction"],
            "notes": rule.get("notes"),
        }

    threshold = rule["threshold"]
    if rule["direction"] == "max":
        passed = actual >= threshold
    else:
        passed = actual <= threshold
    return {
        "name": rule["name"],
        "required": rule["required"],
        "status": "passed" if passed else "failed",
        "actual": actual,
        "threshold": threshold,
        "direction": rule["direction"],
        "notes": rule.get("notes"),
    }


def evaluate_gate_rules(gate_spec: dict[str, Any], metrics: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    results = []
    for section_name in ("offline", "runtime", "stability"):
        actual_metrics = metrics.get(section_name, {})
        for rule in gate_spec["metrics"].get(section_name, []):
            results.append(evaluate_metric_rule(rule, actual_metrics.get(rule["name"])))
    return results


def determine_snapshot_status(gate_results: list[dict[str, Any]]) -> str:
    required_failures = any(
        gate["required"] and gate["status"] in {"failed", "unavailable"} for gate in gate_results
    )
    if required_failures:
        return "failed"
    optional_issues = any(
        (not gate["required"]) and gate["status"] in {"failed", "unavailable"} for gate in gate_results
    )
    if optional_issues:
        return "partial"
    return "passed"


def build_snapshot(
    *,
    service_name: str,
    architecture_version: str,
    model_version: str,
    checkpoint_path: Path,
    gate_spec: dict[str, Any],
    metrics: dict[str, dict[str, Any]],
    gate_results: list[dict[str, Any]],
    artifacts: dict[str, Any],
    metadata: dict[str, Any],
) -> dict[str, Any]:
    status = determine_snapshot_status(gate_results)
    return {
        "service_name": service_name,
        "domain": gate_spec["domain"],
        "architecture_version": architecture_version,
        "model_version": model_version,
        "checkpoint_path": str(checkpoint_path),
        "gate_name": gate_spec["gate_name"],
        "gate_version": gate_spec["version"],
        "status": status,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "metrics": metrics,
        "gates": gate_results,
        "artifacts": artifacts,
        "metadata": metadata,
    }


def validate_snapshot(snapshot: dict[str, Any]) -> None:
    schema = load_json(ROOT / "schemas" / "eval_snapshot.schema.json")
    jsonschema.Draft202012Validator(schema).validate(snapshot)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the candidate evaluation gate and emit a snapshot.")
    parser.add_argument("--checkpoint-path", required=True)
    parser.add_argument("--gate-spec", default="specs/eval_gates/tts_candidate_gate.yaml")
    parser.add_argument("--snapshot-path")
    parser.add_argument("--artifacts-dir", default="runs/candidate_gate")
    parser.add_argument("--service-name", default="korean_tts")
    parser.add_argument("--architecture-version")
    parser.add_argument("--model-version")
    parser.add_argument("--acoustic-samples", type=int, default=3)
    parser.add_argument("--semantic-samples", type=int, default=3)
    parser.add_argument("--smoke-port", type=int, default=8020)
    parser.add_argument("--smoke-text", default="candidate evaluation gate smoke sentence.")
    parser.add_argument("--skip-acoustic", action="store_true")
    parser.add_argument("--skip-semantic", action="store_true")
    parser.add_argument("--skip-smoke", action="store_true")
    args = parser.parse_args()

    checkpoint_path = Path(args.checkpoint_path).resolve()
    architecture_version, model_version = resolve_model_identity(
        checkpoint_path=checkpoint_path,
        architecture_version=args.architecture_version,
        model_version=args.model_version,
    )
    gate_spec = load_yaml((ROOT / args.gate_spec).resolve())
    artifacts_dir = (ROOT / args.artifacts_dir).resolve() / model_version
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    acoustic_report = None
    semantic_report = None
    smoke_report = None

    if not args.skip_acoustic:
        acoustic_report = evaluate_model(
            model_path=str(checkpoint_path),
            test_samples=args.acoustic_samples,
            mcd_threshold=get_metric_threshold(gate_spec, "offline", "mcd_like", 150.0),
            sim_threshold=get_metric_threshold(gate_spec, "offline", "speaker_similarity", 0.8),
        )
        (artifacts_dir / "acoustic_report.json").write_text(
            json.dumps(acoustic_report, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    if not args.skip_semantic:
        semantic_report = validate_model_semantics(
            model_path=str(checkpoint_path),
            test_samples=args.semantic_samples,
            cer_threshold=get_metric_threshold(gate_spec, "offline", "cer", 0.35),
        )
        (artifacts_dir / "semantic_report.json").write_text(
            json.dumps(semantic_report, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    if not args.skip_smoke:
        smoke_report = run_smoke_gate(
            checkpoint_path=checkpoint_path,
            output_dir=artifacts_dir / "smoke",
            model_version=model_version,
            port=args.smoke_port,
            text=args.smoke_text,
        )

    metrics = build_metric_sections(acoustic_report, semantic_report, smoke_report)
    gate_results = evaluate_gate_rules(gate_spec, metrics)
    snapshot_path = Path(args.snapshot_path).resolve() if args.snapshot_path else (
        ROOT / "platform" / "evaluation" / "snapshots" / "tts" / f"{model_version}.snapshot.json"
    )
    snapshot = build_snapshot(
        service_name=args.service_name,
        architecture_version=architecture_version,
        model_version=model_version,
        checkpoint_path=checkpoint_path,
        gate_spec=gate_spec,
        metrics=metrics,
        gate_results=gate_results,
        artifacts={
            "acoustic_report": str(artifacts_dir / "acoustic_report.json") if acoustic_report else None,
            "semantic_report": str(artifacts_dir / "semantic_report.json") if semantic_report else None,
            "smoke_summary": str(artifacts_dir / "smoke" / "summary.json") if smoke_report else None,
            "snapshot_path": str(snapshot_path),
        },
        metadata={
            "skipped_gates": {
                "acoustic": args.skip_acoustic,
                "semantic": args.skip_semantic,
                "smoke": args.skip_smoke,
            },
            "promotion_policy": gate_spec.get("promotion_policy", {}),
        },
    )
    validate_snapshot(snapshot)

    snapshot_path.parent.mkdir(parents=True, exist_ok=True)
    snapshot_path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"snapshot_path": str(snapshot_path), "status": snapshot["status"]}, ensure_ascii=False))
    return 0 if snapshot["status"] in {"passed", "partial"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
