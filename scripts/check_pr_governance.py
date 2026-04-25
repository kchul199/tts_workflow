#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SENSITIVE_PREFIXES = (
    "services/tts/",
    "config/tts/",
    "schemas/",
    "specs/",
    "platform/registry/",
)
REQUIRED_MARKERS = (
    "- RFC:",
    "- Architecture Review:",
    "- Architecture Registry Entry:",
    "- Eval Gate Spec:",
)


def changed_files(base_ref: str) -> list[str]:
    subprocess.run(
        ["git", "fetch", "origin", base_ref, "--depth=1"],
        cwd=ROOT,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    proc = subprocess.run(
        ["git", "diff", "--name-only", f"origin/{base_ref}...HEAD"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def body_has_value(body: str, marker: str) -> bool:
    for line in body.splitlines():
        if line.startswith(marker):
            return bool(line[len(marker) :].strip())
    return False


def main() -> int:
    event_path = os.environ.get("GITHUB_EVENT_PATH")
    base_ref = os.environ.get("GITHUB_BASE_REF")
    if not event_path or not base_ref:
        print("[SKIP] not running in pull_request context")
        return 0

    with open(event_path, "r", encoding="utf-8") as fh:
        event = json.load(fh)

    body = event.get("pull_request", {}).get("body") or ""
    files = changed_files(base_ref)
    architecture_sensitive = any(path.startswith(SENSITIVE_PREFIXES) for path in files)
    print(f"[INFO] changed files: {len(files)}")
    print(f"[INFO] architecture-sensitive change: {architecture_sensitive}")
    if not architecture_sensitive:
        return 0

    missing = [marker for marker in REQUIRED_MARKERS if not body_has_value(body, marker)]
    if missing:
        print("[FAIL] PR body missing required governance references:", file=sys.stderr)
        for marker in missing:
            print(f"  - {marker}", file=sys.stderr)
        return 1

    print("[PASS] PR governance references present")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
