# [Architect's Container] Modern Korean TTS Production Image
FROM python:3.10-slim

WORKDIR /app

# 시스템 라이브러리 설치 (FFmpeg 필수)
RUN apt-get update && apt-get install -y \
    ffmpeg \
    libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

# 의존성 설치
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install openai-whisper jiwer

# 소스 코드 및 설정 복사
COPY services/ ./services/
COPY src/ ./src/
COPY config/ ./config/
COPY schemas/ ./schemas/
COPY GEMINI.md .

# 모델 체크포인트 디렉토리 생성 (Volume 마운트 권장)
RUN mkdir -p checkpoints data/tokens

# 서빙 서버 포트 노출
EXPOSE 8000

# [Architect's Note] 런타임 환경 설정
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

# 실행 명령어
CMD ["python3", "-m", "src.serve"]
