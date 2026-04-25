#!/bin/bash
# [MLOps Pipeline] Stage 2: Automated Training Orchestrator
set -e

echo "----------------------------------------------------------------"
echo "🚀 [Step 2] Flow-matching 메인라인 TTS 학습 시작"
echo "----------------------------------------------------------------"

# 1. WandB 로그인 및 .env 로드
export $(grep -v '^#' .env | xargs)

# 2. 모델 학습 실행 (Hydra Override 지원)
# 99% 완성도 모드로 학습 (Seed 고정, Validation 활성화)
python3 -m src.train \
    train.epochs=200 \
    train.batch_size=4 \
    train.accumulation_steps=8 \
    logging.project_name="tts-mlops-pioneer"

# 3. 학습 종료 후 최신 candidate 체크포인트 확인
if [ -L "checkpoints/latest_candidate.pth" ] || [ -f "checkpoints/latest_candidate.pth" ]; then
    LATEST_CHECKPOINT=$(python3 - <<'PY'
from pathlib import Path
path = Path("checkpoints/latest_candidate.pth")
print(path.resolve())
PY
)
else
    LATEST_CHECKPOINT=$(ls -t checkpoints/flow_matching_tts_*.pth 2>/dev/null | head -1)
fi

if [ -f "$LATEST_CHECKPOINT" ]; then
    echo "✅ [Success] 학습 완료. 체크포인트: $LATEST_CHECKPOINT"
else
    echo "🚨 [Error] 학습 실패 또는 체크포인트를 찾을 수 없습니다."
    exit 1
fi

echo "$LATEST_CHECKPOINT" > .latest_run_ckpt
