# [Design] Modern Codec-Based TTS Architecture

이 문서는 최신 트렌드인 Neural Codec 기반 Transformer TTS 시스템의 설계를 정의합니다.

## 1. 전체 아키텍처 (System Architecture)

```text
Text Input -> [Phonemizer] -> [Text Embedding] -> [Transformer (AR)] -> [Codec Tokens] -> [Neural Codec Decoder] -> WAV Output
```

## 2. 상세 컴포넌트 설계 (Detailed Components)

### 2.1. 데이터 및 코덱 인터페이스 (`src/codec.py`)
- **Neural Codec:** Meta의 `EnCodec`을 활용하여 24kHz 오디오를 초당 75개 정도의 이산 토큰으로 변환.
- **Token Manager:** 토큰 인코딩/디코딩 및 저장 관리.

### 2.2. 현대적 데이터셋 (`src/data.py`)
- **Phoneme Processor:** `g2p_en` 라이브러리를 사용하여 텍스트를 음소 인덱스로 변환.
- **Sequence Bundling:** 텍스트 토큰과 오디오 토큰을 하나의 시퀀스로 묶어 Transformer의 입력으로 제공.

### 2.3. Transformer 모델 (`src/model.py`)
- **Architecture:** GPT-style Decoder-only Transformer.
- **Input:** [Text Tokens] + [Separator] + [Audio Tokens].
- **Output:** 다음 Audio Token에 대한 확률 분포.

### 2.4. 학습 및 추론 (`src/train.py`, `src/infer.py`)
- **Training:** Teacher Forcing 기법을 사용한 Cross-Entropy 학습.
- **Inference:** Top-k/Top-p 샘플링을 통한 순차적 토큰 생성.

## 3. 프로젝트 구조 (Updated)

```text
ai_workflow/
├── src/
│   ├── codec.py     # Neural Codec 연동
│   ├── data.py      # 음소 변환 및 데이터 로더
│   ├── model.py     # Transformer 모델 정의
│   ├── train.py     # 토큰 예측 학습 루프
│   └── infer.py     # 토큰 생성 및 오디오 복원
├── docs/
│   ├── 01_PRD.md
│   └── 02_DESIGN.md
└── Makefile
```
