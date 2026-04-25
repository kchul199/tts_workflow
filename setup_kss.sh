#!/bin/bash

# KSS 데이터셋 구축 자동화 스크립트
echo "[Architect's Report] KSS 데이터셋 다운로드 및 구조화 시작..."

# 1. 디렉토리 생성
mkdir -p data/wavs
mkdir -p data/tokens

# 2. 데이터셋 다운로드 (공식 아카이브 또는 gdown 활용 권장)
# Kaggle API가 설정되어 있다면 아래 명령어로 가능합니다.
# kaggle datasets download -d bryanpark/korean-single-speaker-speech-dataset

echo "----------------------------------------------------------------"
echo "주의: KSS 데이터셋은 약 3GB로, 직접 브라우저에서 다운로드하는 것이 가장 빠를 수 있습니다."
echo "URL: https://www.kaggle.com/datasets/bryanpark/korean-single-speaker-speech-dataset"
echo "다운로드 후 압축을 풀어 모든 .wav 파일을 'data/wavs/' 폴더에 넣어주세요."
echo "대본 파일(transcript.v.1.1.txt)은 'data/' 폴더에 넣어주세요."
echo "----------------------------------------------------------------"

# 3. 데이터셋 구조 확인 안내
echo "[Next Step] 데이터 배치가 완료되면 다음 명령어를 실행하여 전처리를 시작하세요:"
echo "make preprocess"
