#!/bin/bash
# [Master Pipeline] End-to-End TTS MLOps Orchestrator
set -e

echo "================================================================"
echo "🏗️  Pioneer TTS MLOps 파이프라인 가동 (End-to-End)"
echo "================================================================"

# 1. 데이터 파이프라인 (Data Prep & DVC)
chmod +x scripts/prepare_data.sh
./scripts/prepare_data.sh

# 2. 학습 파이프라인 (Training & Experiment Tracking)
chmod +x scripts/train_orchestrator.sh
./scripts/train_orchestrator.sh

# 3. 모델 경로 추출
NEW_MODEL=$(cat .latest_run_ckpt)

# 4. 배포 및 품질 게이트 파이프라인 (Double-Gate Validation & Deploy)
# 이전에 만든 deploy.sh (MCD + CER 검증 포함) 가동
chmod +x deploy.sh
./deploy.sh "$NEW_MODEL"

if [ $? -eq 0 ]; then
    echo "================================================================"
    echo "🎉 [All Stages Success] 파이프라인 전체 공정 완료"
    echo "현재 모델: $NEW_MODEL"
    echo "배포 경로: checkpoints/latest_model.pth"
    echo "================================================================"
else
    echo "🚨 [Critical Error] 품질 게이트 통과 실패. 배포가 중단되었습니다."
    exit 1
fi
