#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import jsonschema


ROOT = Path(__file__).resolve().parents[1]


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_json(path: Path, schema_name: str) -> dict[str, Any]:
    payload = load_json(path)
    schema = load_json(ROOT / "schemas" / schema_name)
    jsonschema.Draft202012Validator(schema).validate(payload)
    return payload


def write_symlink_or_copy(source_path: Path, target_path: Path) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    if target_path.exists() or target_path.is_symlink():
        target_path.unlink()
    try:
        target_path.symlink_to(source_path.resolve())
    except OSError:
        shutil.copy2(source_path, target_path)


def build_promotion_record(
    snapshot: dict[str, Any],
    checkpoint_path: Path,
    environment: str,
    promoted_by: str,
) -> dict[str, Any]:
    return {
        "service_name": snapshot["service_name"],
        "domain": snapshot["domain"],
        "environment": environment,
        "architecture_version": snapshot["architecture_version"],
        "model_version": snapshot["model_version"],
        "checkpoint_path": str(checkpoint_path),
        "snapshot_path": snapshot["artifacts"].get("snapshot_path"),
        "snapshot_status": snapshot["status"],
        "promoted_by": promoted_by,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "promoted",
    }


def update_environment_manifest(environment: str, record: dict[str, Any], snapshot_path: str) -> Path:
    manifest_path = ROOT / "platform" / "runtime" / "environments" / f"tts_{environment}.json"
    manifest = {
        "environment": environment,
        "service_name": record["service_name"],
        "domain": record["domain"],
        "updated_at": record["created_at"],
        "active_release": {
            "model_version": record["model_version"],
            "architecture_version": record["architecture_version"],
            "checkpoint_path": record["checkpoint_path"],
            "snapshot_path": snapshot_path,
        },
        "history": [],
    }
    if manifest_path.exists():
        previous = validate_json(manifest_path, "runtime_environment_manifest.schema.json")
        manifest["history"] = previous.get("history", [])
        active_release = previous.get("active_release")
        if active_release:
            manifest["history"].append(active_release)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Promote a validated TTS candidate to staging or prod.")
    parser.add_argument("--checkpoint-path", required=True)
    parser.add_argument("--snapshot-path", required=True)
    parser.add_argument("--environment", required=True, choices=("staging", "prod"))
    parser.add_argument("--promoted-by", default="local_operator")
    args = parser.parse_args()

    checkpoint_path = Path(args.checkpoint_path).resolve()
    snapshot_path = Path(args.snapshot_path).resolve()
    snapshot = validate_json(snapshot_path, "eval_snapshot.schema.json")
    allowed_statuses = {"passed"} if args.environment == "prod" else {"passed", "partial"}
    if snapshot["status"] not in allowed_statuses:
        raise SystemExit(
            f"Snapshot status must be one of {sorted(allowed_statuses)} for {args.environment}, "
            f"got: {snapshot['status']}"
        )

    record = build_promotion_record(
        snapshot=snapshot,
        checkpoint_path=checkpoint_path,
        environment=args.environment,
        promoted_by=args.promoted_by,
    )
    record["snapshot_path"] = str(snapshot_path)

    record_schema = load_json(ROOT / "schemas" / "promotion_record.schema.json")
    jsonschema.Draft202012Validator(record_schema).validate(record)

    record_dir = ROOT / "platform" / "runtime" / "promotions" / "tts"
    record_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    record_path = record_dir / f"{timestamp}_{args.environment}_{record['model_version']}.json"
    record_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    manifest_path = update_environment_manifest(
        environment=args.environment,
        record=record,
        snapshot_path=str(snapshot_path),
    )

    checkpoint_dir = ROOT / "checkpoints"
    write_symlink_or_copy(checkpoint_path, checkpoint_dir / f"{args.environment}_model.pth")
    if args.environment == "prod":
        write_symlink_or_copy(checkpoint_path, checkpoint_dir / "latest_model.pth")

    print(
        json.dumps(
            {
                "environment": args.environment,
                "record_path": str(record_path),
                "manifest_path": str(manifest_path),
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
