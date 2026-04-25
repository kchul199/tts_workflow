#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

try:
    import yaml
    import jsonschema
except ImportError as exc:  # pragma: no cover
    print(f"Missing dependency: {exc}. Install pyyaml and jsonschema.", file=sys.stderr)
    sys.exit(2)


ROOT = Path(__file__).resolve().parents[1]


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_yaml(path: Path):
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def validate_registry_entries() -> int:
    schema = load_json(ROOT / "schemas" / "architecture_registry.schema.json")
    entries = sorted((ROOT / "platform" / "registry" / "entries").glob("*.json"))
    errors = 0
    for entry in entries:
        try:
            jsonschema.validate(load_json(entry), schema)
            print(f"[OK] registry entry: {entry.relative_to(ROOT)}")
        except Exception as exc:  # pragma: no cover
            errors += 1
            print(f"[ERR] registry entry: {entry.relative_to(ROOT)} -> {exc}", file=sys.stderr)
    return errors


def validate_eval_gates() -> int:
    schema = load_json(ROOT / "schemas" / "eval_gate.schema.json")
    specs = sorted((ROOT / "specs" / "eval_gates").glob("*.yaml"))
    errors = 0
    for spec in specs:
        try:
            jsonschema.validate(load_yaml(spec), schema)
            print(f"[OK] eval gate: {spec.relative_to(ROOT)}")
        except Exception as exc:  # pragma: no cover
            errors += 1
            print(f"[ERR] eval gate: {spec.relative_to(ROOT)} -> {exc}", file=sys.stderr)
    return errors


def validate_plain_json_assets() -> int:
    paths = [
        ROOT / "schemas" / "tts_inference_request.schema.json",
        ROOT / "schemas" / "tts_inference_response.schema.json",
        ROOT / "schemas" / "tts_trace_event.schema.json",
        ROOT / "schemas" / "eval_snapshot.schema.json",
        ROOT / "schemas" / "promotion_record.schema.json",
        ROOT / "schemas" / "runtime_environment_manifest.schema.json",
        ROOT / "schemas" / "service_catalog.schema.json",
        ROOT / "schemas" / "examples" / "tts_architecture_registry.example.json",
    ]
    errors = 0
    for path in paths:
        try:
            load_json(path)
            print(f"[OK] json asset: {path.relative_to(ROOT)}")
        except Exception as exc:  # pragma: no cover
            errors += 1
            print(f"[ERR] json asset: {path.relative_to(ROOT)} -> {exc}", file=sys.stderr)
    return errors


def validate_yaml_assets() -> int:
    paths = [
        ROOT / "specs" / "workflows" / "approval_workflow_status.yaml",
        ROOT / "specs" / "automation" / "registry_eval_automation_rules.yaml",
    ]
    errors = 0
    for path in paths:
        try:
            load_yaml(path)
            print(f"[OK] yaml asset: {path.relative_to(ROOT)}")
        except Exception as exc:  # pragma: no cover
            errors += 1
            print(f"[ERR] yaml asset: {path.relative_to(ROOT)} -> {exc}", file=sys.stderr)
    return errors


def validate_runtime_manifests() -> int:
    schema = load_json(ROOT / "schemas" / "runtime_environment_manifest.schema.json")
    manifests = sorted((ROOT / "platform" / "runtime" / "environments").glob("*.json"))
    errors = 0
    for manifest in manifests:
        try:
            jsonschema.validate(load_json(manifest), schema)
            print(f"[OK] runtime manifest: {manifest.relative_to(ROOT)}")
        except Exception as exc:  # pragma: no cover
            errors += 1
            print(f"[ERR] runtime manifest: {manifest.relative_to(ROOT)} -> {exc}", file=sys.stderr)
    return errors


def validate_promotion_records() -> int:
    schema = load_json(ROOT / "schemas" / "promotion_record.schema.json")
    records = sorted((ROOT / "platform" / "runtime" / "promotions").glob("**/*.json"))
    errors = 0
    for record in records:
        try:
            jsonschema.validate(load_json(record), schema)
            print(f"[OK] promotion record: {record.relative_to(ROOT)}")
        except Exception as exc:  # pragma: no cover
            errors += 1
            print(f"[ERR] promotion record: {record.relative_to(ROOT)} -> {exc}", file=sys.stderr)
    return errors


def validate_service_catalog() -> int:
    schema = load_json(ROOT / "schemas" / "service_catalog.schema.json")
    catalog_path = ROOT / "platform" / "service_catalog" / "services.json"
    try:
        jsonschema.validate(load_json(catalog_path), schema)
        print(f"[OK] service catalog: {catalog_path.relative_to(ROOT)}")
        return 0
    except Exception as exc:  # pragma: no cover
        print(f"[ERR] service catalog: {catalog_path.relative_to(ROOT)} -> {exc}", file=sys.stderr)
        return 1


def main() -> int:
    errors = 0
    errors += validate_registry_entries()
    errors += validate_eval_gates()
    errors += validate_plain_json_assets()
    errors += validate_yaml_assets()
    errors += validate_runtime_manifests()
    errors += validate_promotion_records()
    errors += validate_service_catalog()
    if errors:
        print(f"[FAIL] validation errors: {errors}", file=sys.stderr)
        return 1
    print("[PASS] all architecture assets validated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
