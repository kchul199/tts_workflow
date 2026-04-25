# [Design] Trend-Adaptive TTS Modeling Architecture

## 1. 목적
- 본 문서는 TTS 모델을 외부 모델에 의존하지 않고 scratch로 직접 설계/학습하되, 최신 기술 흐름 변화에 따라 아키텍처를 모듈 단위로 교체할 수 있도록 하는 설계 원칙을 정의한다.
- 핵심 목표는 `지금 시점의 최신 흐름을 반영한 기본형`을 채택하되, 새로운 트렌드가 등장해도 전체 시스템을 갈아엎지 않고 핵심 슬롯만 교체할 수 있게 만드는 것이다.

## 2. 핵심 원칙
- `고정된 모델 하나`를 표준으로 두지 않는다.
- `표현(Representation)`, `백본(Backbone)`, `화자조건화(Speaker Conditioning)`, `디코더/복원(Decoder)`, `샘플러(Sampler)`, `스트리밍(Streaming)`을 독립 슬롯으로 설계한다.
- 최신 논문이 나왔다는 이유만으로 즉시 갈아타지 않는다.
- 아키텍처 변경은 `연구 트렌드 확인 -> 내부 벤치마크 통과 -> 운영 지표 검증 -> 표준 채택` 순으로 이뤄져야 한다.

## 3. 최신 기술 흐름 스냅샷

### 3.1. 2024~2025 확인된 주요 흐름
- `Flow Matching 기반 비자기회귀(NAR)` TTS가 강한 흐름이다.
- `단순화된 alignment-free 또는 duration-free` 설계가 늘고 있다.
- `factorized representation`으로 content, prosody, timbre, acoustic detail을 분리하는 방향이 강화되고 있다.
- `speaker encoder`를 별도 핵심 모듈로 두고, base model 수정 없이 emotion/control을 붙이는 방향이 강하다.
- `LLM backbone`을 text-speech LM에 직접 활용하거나, streaming을 위해 chunk-aware 구조를 넣는 흐름이 있다.
- `RL/post-training`으로 WER, speaker similarity 같은 목적 지표를 직접 최적화하는 흐름이 등장했다.
- `speech tokenizer`도 RVQ 다중 코드북에서 더 낮은 frame rate, scalar/FSQ, diffusion tokenizer, tokenizer-free 구조로 진화 중이다.

### 3.2. 해석
- 현재는 `AR codec LM` 하나로 끝나는 시대가 아니고, `표현 분리 + NAR generation + streaming/latency 최적화 + post-training alignment` 조합이 강해지고 있다.
- 다만 tokenizer-free 또는 완전 end-to-end 구조는 매우 큰 데이터 규모에서 더 유리한 경향이 있어, scratch 환경에서는 바로 표준으로 채택하기보다 연구 트랙으로 운영하는 편이 안전하다.

## 4. 현재 권장 기본형

### 4.1. 결론
- 현재 기준 기본 표준 아키텍처는 `Hierarchical Factorized NAR Flow-Matching TTS`를 권장한다.
- 한 줄로 요약하면 `text/speaker/style -> semantic-prosodic plan -> acoustic generation -> waveform reconstruction` 구조다.

### 4.2. 왜 이 구조인가
- 최신 공개 1차 자료 기준으로, E2 TTS와 F5-TTS는 flow matching 기반 비자기회귀 구조가 단순성과 품질을 동시에 확보할 수 있음을 보여줬다.
- NaturalSpeech 3는 speech를 content, prosody, timbre, acoustic details로 나눠 생성하는 factorization 방향이 품질과 제어성에 유리함을 보였다.
- CosyVoice 2는 LLM backbone과 chunk-aware causal flow matching을 통해 streaming/non-streaming을 단일 체계로 묶는 방향을 제시했다.
- MiniMax-Speech는 learnable speaker encoder를 중심에 두면 base model을 크게 건드리지 않고도 zero-shot voice cloning과 확장 제어가 쉬워짐을 보였다.
- F5R-TTS는 RL post-training으로 WER와 speaker similarity를 직접 개선하는 흐름을 보여줬다.

## 5. 권장 모듈 구조

```text
Text Frontend
  -> Representation Layer
  -> Semantic/Prosody Planner
  -> Acoustic Generator
  -> Waveform Decoder
  -> Post-Training / Alignment Optimization
  -> Streaming Runtime
```

## 6. 슬롯별 설계

### 6.1. Text Frontend
- 역할:
  - text normalization
  - grapheme/phoneme dual input
  - punctuation, numeral, abbreviation handling
  - optional speaker/style/prompt metadata binding

- 권장:
  - 한국어는 grapheme-only 경로와 phoneme/jamo 경로를 둘 다 유지
  - 기본 학습은 dual-path로 두고, 실험적으로 phoneme off가 가능해야 함

- 이유:
  - 최신 flow matching 계열은 단순 문자 입력도 잘 작동하지만, 한국어 발음 안정성 측면에서는 phoneme/jamo path를 버릴 이유가 없다.

### 6.2. Representation Layer
- 이 계층은 가장 자주 바뀔 가능성이 있으므로 반드시 인터페이스화해야 한다.

- 지원해야 할 구현:
  - Mel representation
  - Discrete codec tokens
  - Factorized codec tokens
  - Scalar / FSQ tokenizer
  - Semi-discrete residual representation
  - Tokenizer-free continuous latent

- 현재 기본 권장:
  - `factorized codec or semi-factorized latent`

- 연구 트랙:
  - `low-frame-rate tokenizer`
  - `single-codebook diffusion tokenizer`
  - `tokenizer-free latent TTS`

- 설계 규칙:
  - `SpeechRepEncoder`
  - `SpeechRepDecoder`
  - `SpeechRepMetadata`
  - 세 인터페이스를 공통으로 정의해서 표현만 교체 가능하게 만든다.

### 6.3. Semantic / Prosody Planner
- 역할:
  - text와 conditioning을 받아 content plan과 prosody plan을 만든다.

- 현재 기본 권장:
  - `NAR flow-matching-friendly planner`
  - duration-free 또는 weakly aligned 구조

- 선택 가능한 백본:
  - Transformer encoder
  - DiT-style backbone
  - Zipformer/Conformer hybrid
  - pre-trained LLM backbone adapter

- 권장 방침:
  - scratch 1차 버전은 `Transformer/Conformer hybrid`
  - 2차 연구 트랙에서 `LLM backbone adapter`를 붙이는 구조

- 이유:
  - LLM backbone은 최신 흐름이지만, scratch 환경에서는 데이터와 비용 요구가 크므로 초기에 무조건 표준으로 박는 것보다 adapter-ready로 설계하는 편이 안전하다.

### 6.4. Speaker Conditioning
- 역할:
  - timbre, style, emotion, speaking rate, reference voice 정보를 추출/주입

- 현재 기본 권장:
  - `learnable speaker encoder`를 base model과 분리
  - `speaker embedding`, `style embedding`, `prosody prompt`를 별도 경로로 입력

- 확장 방식:
  - LoRA adapters
  - style token bank
  - text-to-voice description branch

- 설계 규칙:
  - speaker encoder는 독립 훈련 및 교체 가능해야 한다.
  - base TTS model은 speaker encoder 출력 차원과 계약만 맞추면 되게 한다.

### 6.5. Acoustic Generator
- 역할:
  - semantic/prosody plan과 speaker/style condition을 받아 실제 음향 표현을 생성

- 현재 기본 권장:
  - `Flow Matching 기반 NAR generator`

- 후보:
  - DiT-based generator
  - Zipformer-based vector field estimator
  - chunk-aware causal flow matching
  - diffusion decoder

- 현재 실무 권장:
  - non-streaming 우선이면 `DiT/Transformer hybrid`
  - 실시간성까지 고려하면 `Zipformer or chunk-aware flow matching`

### 6.6. Waveform Decoder
- 역할:
  - latent/token/acoustic feature를 waveform으로 복원

- 설계 규칙:
  - vocoder/codec decoder를 TTS generator와 분리
  - 재학습 없이 decoder 교체가 가능해야 함

- 지원 후보:
  - neural codec decoder
  - mel vocoder
  - latent diffusion decoder

### 6.7. Post-Training / Alignment Optimization
- 현재 기본 권장:
  - supervised pretraining 이후 별도 post-training 단계를 둔다.

- 추천 항목:
  - ASR-based intelligibility reward
  - speaker similarity reward
  - pronunciation error mining
  - hard example replay

- 권장 방식:
  - RL 또는 preference optimization은 `optional stage`로 두고, base training과 분리한다.

## 7. 권장 학습 단계

### Stage 0. Representation Pretraining
- speech representation 계층을 먼저 확정하거나 실험군을 병렬로 운영
- 목표:
  - reconstruction quality
  - WER preservation
  - speaker similarity preservation
  - frame rate / bitrate / latency tradeoff 측정

### Stage 1. Base TTS Pretraining
- text -> speech representation 생성 학습
- 기본형은 NAR flow matching
- objective:
  - flow matching loss
  - reconstruction/perceptual losses
  - optional duration consistency regularization

### Stage 2. Speaker/Style Conditioning
- zero-shot speaker conditioning
- style and emotion control
- speaking rate control

### Stage 3. Streaming / Runtime Optimization
- chunk-aware generation
- reduced-step sampling
- distillation
- caching and runtime graph optimization

### Stage 4. Post-Training Optimization
- WER/SIM reward 기반 RL or preference optimization
- failure case replay
- production eval-set regression tuning

## 8. Trend-Adaptive 변경 규칙

### 8.1. 변경 단위
- 다음 중 하나만 교체 가능해야 한다.
  - representation layer
  - backbone
  - speaker encoder
  - decoder
  - sampler
  - post-training strategy

### 8.2. 변경 트리거
- 최근 6~12개월 내 주요 1차 자료에서 반복적으로 나타나는 방향일 것
- 내부 고정 평가셋에서 다음 중 2개 이상 개선할 것
  - CER/WER
  - speaker similarity
  - MOS proxy
  - latency/RTF
  - streaming first-token latency
  - training stability
  - memory/cost

### 8.3. 채택 원칙
- 새 구조가 좋아 보여도 바로 메인라인으로 올리지 않는다.
- `research branch -> shadow benchmark -> candidate architecture -> platform standard` 순으로 승격한다.

## 9. 현재 시점의 채택/보류 권고

### 9.1. 지금 바로 채택 권고
- NAR flow matching
- factorized or semi-factorized speech representation
- learnable speaker encoder
- optional streaming path를 고려한 generator 설계
- post-training stage 분리

### 9.2. 연구 트랙으로 보류
- full tokenizer-free end-to-end TTS
- giant LLM backbone full adoption
- overly large AR codec LM as the only mainline

### 9.3. 이유
- tokenizer-free와 거대 LLM backbone은 최신 흐름이지만, 공개 자료상 대규모 데이터와 연산 자원을 강하게 전제하는 경우가 많다.
- scratch 프로젝트에서는 메인라인을 너무 무겁게 잡으면 연구 속도와 운영성 모두 악화될 수 있다.

## 10. 운영 관점의 아키텍처 정책

### 10.1. 분기별 리뷰
- 분기마다 최신 논문과 공개 구현을 리뷰
- `표현`, `생성기`, `speaker conditioning`, `streaming` 4개 축으로 정리

### 10.2. 벤치마크 세트 고정
- 모델이 바뀌어도 같은 평가세트로 비교
- 최소 포함:
  - 일반 문장
  - 숫자/날짜/약어
  - 장문
  - 스타일/감정
  - zero-shot voice prompt
  - noisy prompt
  - low-resource domain text

### 10.3. 메인라인과 실험라인 분리
- Mainline:
  - 현재 운영 가능한 표준 구조
- Research:
  - tokenizer-free
  - new tokenizer
  - new backbone
  - RL variants

## 11. 최종 권장안
- 2026년 4월 20일 기준으로는 `Factorized Representation + Learnable Speaker Encoder + NAR Flow Matching Generator + Optional Streaming Path + Post-Training Reward Optimization` 조합을 표준 기본형으로 추천한다.
- 아키텍처는 고정형이 아니라 슬롯형이어야 하며, 특히 `representation layer`와 `generator backbone`을 교체 가능한 구조로 설계해야 한다.
- 최신 기술 트렌드가 바뀌면 전체 모델을 폐기하는 방식이 아니라, `표현`, `생성기`, `speaker conditioning`, `post-training` 중 해당 축만 교체하는 것이 바람직하다.

## 12. 참고한 최신 1차 자료
- E2 TTS, arXiv, 2024-06-26
- F5-TTS, arXiv, 2024-10-09
- NaturalSpeech 3, arXiv, 2024-03-05
- CosyVoice 2, arXiv, 2024-12-13
- F5R-TTS, arXiv, 2025-04-03
- MiniMax-Speech, arXiv, 2025-05-12
- ZipVoice, arXiv, 2025-06-16
- TaDiCodec, arXiv, 2025-08-22
- VoxCPM, arXiv, 2025-09-29

## 13. 실행 관점 참조 아키텍처

```mermaid
flowchart LR
    TXT["Text Frontend<br/>normalize, g2p, jamo, metadata"] --> PLAN["Semantic / Prosody Planner"]
    REF["Reference Audio<br/>speaker, style, prosody prompt"] --> SPK["Speaker / Style Encoder"]
    PLAN --> GEN["Acoustic Generator<br/>NAR Flow Matching"]
    SPK --> GEN
    REP["Speech Representation Layer<br/>codec / factorized latent / scalar latent"] <---> GEN
    REP --> DEC["Waveform Decoder"]
    DEC --> WAV["Waveform Output"]
    GEN --> POST["Post-Training / Reward Optimization"]
    GEN --> STR["Streaming Runtime / Distilled Sampler"]
```

### 해석
- `Semantic / Prosody Planner`와 `Acoustic Generator`를 분리해 두면, 최신 backbone을 교체하더라도 화자조건화와 복원 계층을 재사용할 수 있다.
- `Speech Representation Layer`를 별도 슬롯으로 떼면 codec 계열과 tokenizer-free 계열을 병행 실험할 수 있다.
- `Post-Training`과 `Streaming Runtime`은 본 학습 그래프에 억지로 넣지 않고, 후단 최적화 단계로 독립시키는 편이 유지보수에 유리하다.

## 14. 필수 모듈 인터페이스 계약

### 14.1. 공통 계약 원칙
- 모든 주요 모듈은 입력/출력 shape, sample rate, frame rate, condition schema를 명시적으로 선언해야 한다.
- 내부 구현이 바뀌어도 아래 계약은 깨지지 않아야 한다.

### 14.2. 권장 인터페이스
- `TextFrontend.encode(text, metadata) -> TextCondition`
- `SpeakerEncoder.encode(wav, transcript=None) -> SpeakerCondition`
- `SpeechRepEncoder.encode(wav) -> SpeechRepresentation`
- `Planner.forward(TextCondition, SpeakerCondition) -> SemanticPlan`
- `Generator.forward(SemanticPlan, SpeakerCondition, optional_prompt) -> AcousticRepresentation`
- `SpeechRepDecoder.decode(AcousticRepresentation) -> wav`
- `Sampler.generate(model_inputs, runtime_profile) -> AcousticRepresentation`

### 14.3. 필수 메타데이터
- `sample_rate`
- `frame_rate`
- `representation_type`
- `tokenizer_version`
- `speaker_condition_dim`
- `style_condition_dim`
- `streaming_supported`
- `max_context_seconds`

### 14.4. 이유
- 나중에 tokenizer를 교체하거나 LLM adapter를 붙일 때 실제로 깨지는 지점은 모델 수식보다 인터페이스 계약이다.
- 이 계약을 먼저 고정하면 아키텍처 실험이 많아져도 파이프라인과 평가 코드가 덜 흔들린다.

## 15. 운영 프로파일별 아키텍처 프로파일

### 15.1. Base Profile
- 목적:
  - 첫 scratch 메인라인
- 권장:
  - factorized codec or semi-factorized latent
  - Transformer/Conformer hybrid planner
  - DiT or Transformer hybrid flow-matching generator
  - learnable speaker encoder
- 특징:
  - 구현 난이도와 최신성을 균형 있게 맞춘 기본형

### 15.2. Streaming Profile
- 목적:
  - 콜봇/실시간 음성 인터랙션
- 권장:
  - low-frame-rate representation
  - chunk-aware causal flow matching
  - reduced-step sampler or distilled sampler
  - cache-aware speaker/style conditioning
- 추가 지표:
  - first-token latency
  - chunk stitching quality
  - long-session stability

### 15.3. Premium Quality Profile
- 목적:
  - 고품질 낭독, 브랜디드 보이스, 콘텐츠 제작
- 권장:
  - richer factorized representation
  - larger planner/generator backbone
  - stronger style and prosody control
  - optional post-training reward optimization
- 추가 지표:
  - MOS proxy
  - style adherence
  - long-form consistency

### 15.4. Research Profile
- 목적:
  - 신규 트렌드 검증
- 후보:
  - tokenizer-free latent
  - LLM backbone adapter
  - RL or preference optimization variants
  - new speech tokenizer families
- 규칙:
  - 운영 반영 전까지는 메인라인과 평가셋을 공유하되 배포 경로는 분리한다.

## 16. 아키텍처 레지스트리와 승격 절차

### 16.1. 아키텍처도 버전 관리 대상이어야 한다
- 모델 체크포인트만 저장하면 안 되고, 아래 조합 전체를 하나의 아키텍처 버전으로 관리해야 한다.
  - text frontend version
  - representation version
  - planner version
  - generator version
  - speaker encoder version
  - decoder version
  - sampler version
  - post-training recipe version

### 16.2. 권장 상태
- `research`
- `candidate`
- `mainline`
- `deprecated`
- `archived`

### 16.3. 승격 절차
1. 최신 트렌드 후보 선정
2. 연구 브랜치 구현
3. 고정 오프라인 평가셋 비교
4. 런타임/비용 측정
5. 실패 케이스 분석
6. candidate 지정
7. shadow or canary 검증
8. mainline 승격

### 16.4. 필수 기록 항목
- 채택 근거 논문
- 구현 commit
- 실험 데이터 버전
- 품질 지표 비교표
- 비용/메모리 비교표
- known regression 목록

## 17. 필수 평가 게이트와 교체 조건

### 17.1. 오프라인 품질 게이트
- CER/WER
- speaker similarity
- MOS proxy or neural perceptual metric
- pronunciation regression set pass 여부
- style control consistency

### 17.2. 런타임 게이트
- RTF
- P50/P95 latency
- streaming first-token latency
- GPU memory peak
- tokens or frames per second

### 17.3. 안정성 게이트
- training divergence rate
- NaN/overflow 발생 빈도
- long-form repetition or collapse rate
- prompt sensitivity variance

### 17.4. 교체 조건
- 신구 아키텍처 비교 시 최소 다음 중 하나는 명확히 좋아야 한다.
  - 품질
  - latency
  - 비용
  - 제어성
  - 학습 안정성

- 동시에 다음 중 어느 하나도 치명적으로 악화되면 안 된다.
  - 발음 정확도
  - 화자 유사도
  - 운영 복잡도
  - 디버깅 가능성

## 18. 구현 구조 권장안

```text
services/tts/
├── frontends/
├── representations/
├── planners/
├── generators/
├── speaker_encoders/
├── decoders/
├── samplers/
├── recipes/
└── runtime_profiles/
```

### 구현 규칙
- `representations/`, `generators/`, `speaker_encoders/`는 반드시 교체 가능한 플러그인 디렉터리로 둔다.
- `recipes/`에는 학습 단계 조합과 loss recipe를 둔다.
- `runtime_profiles/`에는 `base`, `streaming`, `premium` 설정을 분리한다.

### 기대 효과
- 최신 트렌드가 바뀌어도 파일 트리 전체를 흔들지 않고 특정 슬롯만 실험/교체할 수 있다.
- 운영형 메인라인과 연구형 실험라인을 코드 구조 수준에서 분리할 수 있다.
