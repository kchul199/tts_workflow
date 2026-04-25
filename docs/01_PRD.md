# [PRD] Codec-Based Transformer TTS Project (Modern Era)

이 문서는 최신 딥러닝 트렌드(Neural Audio Codec 및 LLM 스타일의 Transformer)를 반영하여 기초부터 학습하는 고품질 TTS 모델 개발을 위한 요구사항 정의서입니다.

## 1. 프로젝트 목표 (Project Goals)
- **현대적 패러다임 도입:** 음성을 연속적인 신호(Signal)가 아닌, 압축된 토큰(Token)의 언어로 취급하여 Transformer 모델이 이를 예측하도록 합니다. (VALL-E, ChatTTS 스타일)
- **Zero-shot 적응성:** 3~5초의 화자 샘플 오디오 프롬프트를 통해 목소리 특징을 주입할 수 있는 구조 설계.
- **고음질 합성:** Mel-Spectrogram 대비 선명한 Neural Codec 기반 오디오 복원.

## 2. 핵심 기능 요구사항 (Core Features)

### 2.1. 고도화된 데이터 전처리 (Advanced Preprocessing)
- **음소화 (Phonemization):** 문자를 발음 기호(Phonemes)로 변환하여 발음의 정확도를 높입니다.
- **Neural Audio Codec (EnCodec):** 학습용 WAV 파일을 이산 토큰(Discrete Tokens)으로 압축하여 토큰화된 데이터셋을 구축합니다.

### 2.2. 토큰 예측 모델 (Token Prediction Model)
- **Autoregressive (AR) Transformer:** 텍스트 음소(조건)를 입력받아 음성 토큰을 하나씩 예측하는 GPT 스타일의 신경망.
- **Cross-Entropy Loss:** 다음 토큰을 맞추는 확률을 극대화하는 방향으로 학습.

### 2.3. 오디오 복원 (Audio Reconstruction)
- 예측된 토큰을 EnCodec의 디코더에 통과시켜 최종 WAV 파일 생성.

## 3. 기술 제약 및 환경 (Technical Constraints)
- **언어:** Python 3.10+
- **프레임워크:** PyTorch, EnCodec, Transformers
- **권장 사양:** GPU(CUDA) 환경 (이산 토큰 방식은 계산량이 많으므로 권장)
