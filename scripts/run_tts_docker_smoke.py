#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.run_tts_e2e_smoke import http_json, wait_for_server


def run(cmd: list[str], **kwargs):
    return subprocess.run(cmd, cwd=ROOT, check=True, text=True, **kwargs)


def docker_available() -> bool:
    return shutil.which("docker") is not None


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the Docker image and run an HTTP smoke test.")
    parser.add_argument("--tag", default="korean-tts:docker-smoke")
    parser.add_argument("--port", type=int, default=8030)
    parser.add_argument("--output-dir", default="runs/docker_smoke")
    parser.add_argument("--checkpoint-path")
    parser.add_argument("--text", default="Docker smoke test sentence.")
    parser.add_argument("--keep-image", action="store_true")
    parser.add_argument("--keep-container", action="store_true")
    args = parser.parse_args()

    if not docker_available():
        raise SystemExit("docker command is not available in this environment.")

    output_dir = (ROOT / args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    summary_path = output_dir / "summary.json"
    log_path = output_dir / "docker_logs.txt"
    container_name = f"tts-docker-smoke-{int(time.time())}"
    base_url = f"http://127.0.0.1:{args.port}"

    run(["docker", "build", "-t", args.tag, "."])

    run_cmd = [
        "docker",
        "run",
        "-d",
        "--rm",
        "--name",
        container_name,
        "-p",
        f"{args.port}:8000",
        "-e",
        "TTS_MODEL_VERSION=docker_smoke",
        "-e",
        "TTS_TRACE_DIR=/tmp/traces",
        "-e",
        "TTS_OUTPUT_DIR=/tmp/serve_outputs",
    ]
    if args.checkpoint_path:
        checkpoint_path = Path(args.checkpoint_path).resolve()
        run_cmd.extend(
            [
                "-v",
                f"{checkpoint_path.parent}:/app/checkpoints:ro",
                "-e",
                f"TTS_CHECKPOINT_PATH=/app/checkpoints/{checkpoint_path.name}",
            ]
        )
    run_cmd.append(args.tag)
    container_id = run(run_cmd, capture_output=True).stdout.strip()

    summary = {
        "tag": args.tag,
        "container_id": container_id,
        "container_name": container_name,
        "base_url": base_url,
        "checkpoint_path": args.checkpoint_path,
    }
    try:
        summary["health"] = wait_for_server(base_url, timeout_seconds=180.0)
        payload = {
            "request_id": "docker-smoke-1",
            "text": args.text,
            "runtime_profile": "base",
            "output_format": "wav",
            "trace": {"trace_id": "docker-smoke-trace-1"},
        }
        response = http_json("POST", f"{base_url}/v1/tts", payload=payload, timeout=180.0)
        trace_list = http_json("GET", f"{base_url}/v1/traces?limit=5", timeout=30.0)
        trace_summary = http_json("GET", f"{base_url}/v1/traces/docker-smoke-trace-1", timeout=30.0)
        summary["response"] = response
        summary["trace_list_total"] = trace_list["total"]
        summary["trace_event_count"] = trace_summary["event_count"]
        summary["status"] = "passed"
    except Exception as exc:  # noqa: BLE001
        summary["status"] = "failed"
        summary["error"] = str(exc)
        raise
    finally:
        logs = subprocess.run(
            ["docker", "logs", container_name],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        log_path.write_text((logs.stdout or "") + (logs.stderr or ""), encoding="utf-8")
        summary["log_path"] = str(log_path)
        summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        if not args.keep_container:
            subprocess.run(["docker", "stop", container_name], cwd=ROOT, check=False, capture_output=True)
        if not args.keep_image:
            subprocess.run(["docker", "rmi", args.tag], cwd=ROOT, check=False, capture_output=True)

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
