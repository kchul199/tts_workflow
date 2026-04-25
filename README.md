# Modern Codec-Based Transformer TTS (ai_workflow) 🎙️

> **Next-Generation Korean TTS System based on Neural Audio Codec & Flow-Matching DiT**

본 프로젝트는 음성 데이터를 '이산 토큰(Discrete Tokens)'으로 취급하는 LLM 패러다임의 최신 TTS 아키텍처를 구현합니다. Meta의 EnCodec과 Flow-Matching 기반의 Diffusion Transformer를 결합하여 압도적인 음질과 추론 속도를 제공합니다.

---

## 🌟 핵심 특징 (Key Features)

- **현대적 아키텍처:** 전통적인 방식에서 벗어난 `Planner (Transformer/Conformer)` + `Generator (Flow-Matching DiT)` 구조.
- **고성능 최적화:** 
  - **Phase 1~3:** Heun Solver, KV-Caching, FP16/INT8 양자화 적용.
  - **Phase 4:** LRU 기반 플래너 캐시 및 Hann Window 크로스페이딩 (스트리밍 최적화).
- **한국어 특화 프론트엔드:** 숫자 정규화 및 규칙 기반 KoG2P(음운 변화) 엔진 탑재.
- **MLOps 기반:** Recipe 기반의 유연한 학습 및 자동화된 품질 검증(Quality Gate) 파이프라인.

---

## 🏗️ 서비스 구성도 (Architecture)

```mermaid
sequenceDiagram
    participant U as User (사용자)
    participant FE as Frontend (언어 처리)
    participant PL as Planner (운율 계획)
    participant GE as Generator (음향 생성)
    participant DE as Decoder (오디오 복원)

    U->>FE: 텍스트 입력 ("신라의 123%")
    Note over FE: 정규화 & KoG2P 적용
    FE->>PL: 발음열 자소 토큰 전달
    Note over PL: LRU 캐시 확인 & Duration 예측
    PL->>GE: Semantic Plan (운율 정보)
    Note over GE: Flow-Matching (1~10 step)
    GE->>DE: Codec Latent Tokens
    Note over DE: EnCodec Decoding & Cross-fading
    DE-->>U: 최종 오디오 출력 (.wav / Stream)
```

---

## 📂 프로젝트 구성 (Project Structure)

```text
ai_workflow/
├── src/                # 핵심 로직 (Data, Stack, Train, Infer)
├── services/           # TTS 컴포넌트 라이브러리 (Planner, Generator, Decoder 등)
├── scripts/            # 실행 스크립트 (ONNX Export, Quality Gate, Data Prep)
├── config/             # YAML 기반 모델 및 서비스 설정
├── docs/               # 상세 설계서 및 최적화 로드맵
├── tests/              # 유닛 및 통합 테스트 코드
└── GEMINI.md           # AI 에이전트용 개발 가이드라인
```

---

## ⚙️ 설치 방법 (Installation)

### 1. 환경 준비
Python 3.10 이상의 환경이 필요합니다.

```bash
git clone https://github.com/kchul199/tts_workflow.git
cd tts_workflow
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
```

### 2. 의존성 설치
```bash
pip install -r requirements.txt
```

### 3. 데이터셋 준비 (선택 사항)
학습을 원할 경우 [KSS Dataset](https://www.kaggle.com/datasets/bryanpark/korean-single-speaker-speech-dataset) 등을 다운로드하여 `data/` 디렉토리에 배치하십시오.

---

## 🚀 사용 및 테스트 방법 (Usage & Test)

### 1. 기본 추론 테스트
```bash
export PYTHONPATH=$PYTHONPATH:.
python3 src/infer.py --text "안녕하세요, 최적화된 TTS 시스템입니다." --output output.wav
```

### 2. 단계별 최적화 검증 (Tests)
```bash
# 전체 테스트 실행
pytest tests/

# 특정 단계 최적화 테스트 (예: Phase 5 언어 처리)
python3 tests/test_phase5_linguistic.py
```

### 3. 배포 후보 검증 (Quality Gate)
```bash
python3 scripts/verify_production_candidate.py
```

---

## 🛠️ 트러블슈팅 (Troubleshooting)

- **ModuleNotFoundError:** 실행 전 반드시 `export PYTHONPATH=$PYTHONPATH:.`를 실행했는지 확인하세요.
- **CUDA/MPS 관련:** 이 프로젝트는 NVIDIA GPU(CUDA) 및 Apple Silicon(MPS) 가속을 지원합니다. 장치가 없을 경우 자동으로 CPU로 전환됩니다.
- **ONNX Export 에러:** `onnx` 및 `onnxscript` 라이브러리가 설치되어 있는지 확인하세요.
- **음질 문제:** 스트리밍 시 틱 노이즈가 발생한다면 `src/tts_stack.py`의 `overlap_frames` 설정을 조정해 보세요.

---

## 📜 라이선스 및 기여
이 프로젝트는 교육 및 연구 목적으로 제작되었습니다. 기여는 언제나 환영합니다!

**Senior TTS Architect:** [LKChul]
**Contact:** [kchul199@gmail.com]
