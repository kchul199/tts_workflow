#!/bin/bash
set -euo pipefail

MODEL_PATH=${1:-}
if [ -z "$MODEL_PATH" ]; then
  echo "Usage: scripts/promote_tts_production.sh <checkpoint-path>"
  exit 1
fi

MODEL_STEM=$(basename "$MODEL_PATH" .pth)
SNAPSHOT_PATH="platform/evaluation/snapshots/tts/${MODEL_STEM}.snapshot.json"

python3 scripts/run_tts_candidate_gate.py \
  --checkpoint-path "$MODEL_PATH" \
  --snapshot-path "$SNAPSHOT_PATH" \
  --artifacts-dir runs/candidate_gate

python3 scripts/promote_tts_release.py \
  --checkpoint-path "$MODEL_PATH" \
  --snapshot-path "$SNAPSHOT_PATH" \
  --environment prod
