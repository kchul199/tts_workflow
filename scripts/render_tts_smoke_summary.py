#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path


def render_summary(summary: dict) -> str:
    health = summary.get("health", {})
    sync = summary.get("sync", {})
    stream = summary.get("stream", {})
    lines = [
        "## TTS Smoke Summary",
        "",
        f"- Status: `{summary.get('status', 'unknown')}`",
        f"- Base URL: `{summary.get('base_url', 'n/a')}`",
        f"- Health: `{health.get('status', 'unknown')}`",
        f"- Sync trace events: `{sync.get('trace_event_count', 0)}`",
        f"- Stream trace events: `{stream.get('trace_event_count', 0)}`",
        f"- Stream bytes: `{stream.get('byte_length', 0)}`",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--summary", required=True)
    args = parser.parse_args()
    summary = json.loads(Path(args.summary).read_text(encoding="utf-8"))
    print(render_summary(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
