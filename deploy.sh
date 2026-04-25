#!/bin/bash
set -euo pipefail

echo "================================================================"
echo "TTS 승격 파이프라인"
echo "================================================================"

MODEL_PATH=${1:-}
TARGET_ENV=${2:-prod}

if [ -z "$MODEL_PATH" ]; then
    echo "Usage: ./deploy.sh <checkpoint-path> [staging|prod]"
    exit 1
fi

if [ "$TARGET_ENV" = "staging" ]; then
    echo "[Step] staging 승격을 시작합니다."
    bash scripts/promote_tts_staging.sh "$MODEL_PATH"
elif [ "$TARGET_ENV" = "prod" ]; then
    echo "[Step] prod 승격을 시작합니다."
    bash scripts/promote_tts_production.sh "$MODEL_PATH"
else
    echo "Unsupported target environment: $TARGET_ENV"
    exit 1
fi

echo "================================================================"
echo "승격 성공: $TARGET_ENV 환경이 최신 릴리스를 참조합니다."
echo "================================================================"
