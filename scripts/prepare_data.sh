#!/bin/bash
# [MLOps Pipeline] Stage 1: Data Preparation & Lineage
set -e

echo "----------------------------------------------------------------"
echo "📊 [Step 1] 데이터 준비 및 계보 추적 시작"
echo "----------------------------------------------------------------"

# 1. DVC를 통한 데이터 버전 체크 (데이터가 없으면 가져오거나 생성)
if [ ! -d ".dvc" ]; then
    echo "[Log] DVC 초기화 중..."
    dvc init --no-scm
fi

# 2. 원본 데이터 및 전처리 토큰 추적
dvc add data/wavs data/transcript.v.1.4.txt 2>/dev/null || true

# 3. 전처리 실행 (Parallel Tokenization)
echo "[Log] 병렬 전처리 가동 (WAV -> EnCodec Tokens)..."
python3 -m src.preprocess --wav_dir data/wavs --out_dir data/tokens

# 4. 결과물 DVC 커밋
dvc add data/tokens
echo "✅ [Success] 데이터 준비 완료 및 버전 기록됨."
