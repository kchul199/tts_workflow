#!/usr/bin/env python3
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the stricter TTS mainline evaluation gate.")
    parser.add_argument("--checkpoint-path", required=True)
    parser.add_argument("--snapshot-path")
    parser.add_argument("--artifacts-dir", default="runs/mainline_gate")
    parser.add_argument("--service-name", default="korean_tts")
    parser.add_argument("--architecture-version")
    parser.add_argument("--model-version")
    parser.add_argument("--acoustic-samples", type=int, default=3)
    parser.add_argument("--semantic-samples", type=int, default=3)
    parser.add_argument("--smoke-port", type=int, default=8025)
    parser.add_argument("--smoke-text", default="mainline evaluation gate smoke sentence.")
    parser.add_argument("--skip-acoustic", action="store_true")
    parser.add_argument("--skip-semantic", action="store_true")
    parser.add_argument("--skip-smoke", action="store_true")
    args = parser.parse_args()

    cmd = [
        sys.executable,
        str(ROOT / "scripts" / "run_tts_candidate_gate.py"),
        "--checkpoint-path",
        args.checkpoint_path,
        "--gate-spec",
        "specs/eval_gates/tts_mainline_gate.yaml",
        "--artifacts-dir",
        args.artifacts_dir,
        "--service-name",
        args.service_name,
        "--acoustic-samples",
        str(args.acoustic_samples),
        "--semantic-samples",
        str(args.semantic_samples),
        "--smoke-port",
        str(args.smoke_port),
        "--smoke-text",
        args.smoke_text,
    ]
    if args.snapshot_path:
        cmd.extend(["--snapshot-path", args.snapshot_path])
    if args.architecture_version:
        cmd.extend(["--architecture-version", args.architecture_version])
    if args.model_version:
        cmd.extend(["--model-version", args.model_version])
    if args.skip_acoustic:
        cmd.append("--skip-acoustic")
    if args.skip_semantic:
        cmd.append("--skip-semantic")
    if args.skip_smoke:
        cmd.append("--skip-smoke")
    return subprocess.run(cmd, cwd=ROOT, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
