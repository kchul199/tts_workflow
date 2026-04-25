from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib import error, request
import wave


REPO_ROOT = Path(__file__).resolve().parents[1]


def http_json(method: str, url: str, payload: dict | None = None, timeout: float = 120.0) -> dict:
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = request.Request(url, data=data, headers=headers, method=method)
    with request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def http_stream(method: str, url: str, payload: dict, timeout: float = 120.0) -> bytes:
    req = request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method=method,
    )
    raw_bytes = bytearray()
    with request.urlopen(req, timeout=timeout) as response:
        while True:
            chunk = response.read(4096)
            if not chunk:
                break
            raw_bytes.extend(chunk)
    return bytes(raw_bytes)


def wait_for_server(base_url: str, timeout_seconds: float) -> dict:
    deadline = time.time() + timeout_seconds
    last_error: Exception | None = None
    while time.time() < deadline:
        try:
            return http_json("GET", f"{base_url}/health", timeout=5.0)
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            time.sleep(1.0)
    raise RuntimeError(f"Server did not become ready within {timeout_seconds} seconds: {last_error}")


def write_pcm_as_wav(pcm_bytes: bytes, wav_path: Path) -> None:
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(wav_path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(24000)
        wav_file.writeframes(pcm_bytes)


def main() -> None:
    parser = argparse.ArgumentParser(description="Launch uvicorn and run TTS end-to-end smoke checks")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8010)
    parser.add_argument("--text", default="엔드투엔드 스모크 테스트 문장입니다.")
    parser.add_argument("--timeout-seconds", type=float, default=180.0)
    parser.add_argument("--output-dir", default="runs/e2e_smoke")
    parser.add_argument("--checkpoint-path")
    parser.add_argument("--model-version", default="e2e_smoke_candidate")
    parser.add_argument("--skip-sync", action="store_true")
    parser.add_argument("--skip-stream", action="store_true")
    parser.add_argument("--keep-server", action="store_true")
    args = parser.parse_args()

    output_dir = (REPO_ROOT / args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    server_log_path = output_dir / "uvicorn.log"
    summary_path = output_dir / "summary.json"

    base_url = f"http://{args.host}:{args.port}"
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "src.serve:app",
        "--host",
        args.host,
        "--port",
        str(args.port),
    ]
    server_env = os.environ.copy()
    server_env["TTS_TRACE_DIR"] = str((output_dir / "traces").resolve())
    server_env["TTS_OUTPUT_DIR"] = str((output_dir / "serve_outputs").resolve())
    server_env["TTS_MODEL_VERSION"] = args.model_version
    if args.checkpoint_path:
        checkpoint_path = Path(args.checkpoint_path)
        if not checkpoint_path.is_absolute():
            checkpoint_path = (REPO_ROOT / checkpoint_path).resolve()
        server_env["TTS_CHECKPOINT_PATH"] = str(checkpoint_path)
    with server_log_path.open("w", encoding="utf-8") as log_file:
        server_proc = subprocess.Popen(
            cmd,
            cwd=REPO_ROOT,
            env=server_env,
            stdout=log_file,
            stderr=subprocess.STDOUT,
        )

    summary: dict[str, object] = {
        "base_url": base_url,
        "output_dir": str(output_dir),
        "server_log": str(server_log_path),
        "checkpoint_path": args.checkpoint_path,
    }

    try:
        health = wait_for_server(base_url, timeout_seconds=args.timeout_seconds)
        summary["health"] = health

        if not args.skip_sync:
            sync_trace_id = "trace-e2e-sync-1"
            sync_payload = {
                "request_id": "e2e-sync-1",
                "text": args.text,
                "runtime_profile": "base",
                "output_format": "wav",
                "trace": {"trace_id": sync_trace_id},
            }
            sync_response = http_json("POST", f"{base_url}/v1/tts", payload=sync_payload, timeout=args.timeout_seconds)
            audio_uri = Path(sync_response["audio_uri"])
            if not audio_uri.exists():
                raise RuntimeError(f"Sync TTS output file missing: {audio_uri}")
            sync_trace = http_json("GET", f"{base_url}/v1/traces/{sync_trace_id}", timeout=30.0)
            summary["sync"] = {
                "response": sync_response,
                "trace_event_count": sync_trace["event_count"],
            }

        if not args.skip_stream:
            stream_trace_id = "trace-e2e-stream-1"
            stream_payload = {
                "request_id": "e2e-stream-1",
                "text": args.text,
                "runtime_profile": "streaming",
                "output_format": "pcm16",
                "stream": True,
                "trace": {"trace_id": stream_trace_id},
            }
            pcm_bytes = http_stream(
                "POST",
                f"{base_url}/v1/tts/stream",
                payload=stream_payload,
                timeout=args.timeout_seconds,
            )
            if not pcm_bytes:
                raise RuntimeError("Streaming endpoint returned no bytes.")
            pcm_path = output_dir / "e2e_stream_output.pcm"
            wav_path = output_dir / "e2e_stream_output.wav"
            pcm_path.write_bytes(pcm_bytes)
            write_pcm_as_wav(pcm_bytes, wav_path)
            stream_trace = http_json("GET", f"{base_url}/v1/traces/{stream_trace_id}", timeout=30.0)
            summary["stream"] = {
                "pcm_path": str(pcm_path),
                "wav_path": str(wav_path),
                "byte_length": len(pcm_bytes),
                "trace_event_count": stream_trace["event_count"],
            }

        summary["status"] = "passed"
        summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    except error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")
        summary["status"] = "failed"
        summary["http_error"] = {"status": exc.code, "body": body}
        summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        raise
    except Exception:  # noqa: BLE001
        summary["status"] = "failed"
        summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        raise
    finally:
        if not args.keep_server:
            server_proc.terminate()
            try:
                server_proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                server_proc.kill()
                server_proc.wait(timeout=10)


if __name__ == "__main__":
    main()
