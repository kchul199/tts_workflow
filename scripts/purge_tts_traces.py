#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path

from services.tts.runtime.service import TTSRuntimeService


def build_admin_service(trace_dir: str, retention_days: int) -> TTSRuntimeService:
    service = TTSRuntimeService.__new__(TTSRuntimeService)
    service.trace_dir = Path(trace_dir)
    service.trace_dir.mkdir(parents=True, exist_ok=True)
    service.trace_retention_days = retention_days
    service.persist_traces = True
    service.validate_payloads = False
    service.schemas = {}
    return service


def main() -> int:
    parser = argparse.ArgumentParser(description="Purge old TTS trace files.")
    parser.add_argument("--trace-dir", default="runs/traces/tts")
    parser.add_argument("--older-than-days", type=int, default=7)
    args = parser.parse_args()

    service = build_admin_service(args.trace_dir, args.older_than_days)
    result = service.purge_old_traces(older_than_days=args.older_than_days)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
