# [Design] TTS Codebase Structure Draft

## 1. 목적
- 본 문서는 scratch 기반 TTS 아키텍처를 실제 코드로 옮길 때 사용할 권장 폴더 구조 초안을 정의한다.
- 목표는 `메인라인 모델`, `연구 모델`, `공통 플랫폼`, `평가`, `런타임`을 분리해 트렌드 변화에 따른 교체와 운영 안정성을 동시에 확보하는 것이다.

## 2. 설계 원칙
- 현재 `src/`의 단일 패키지 구조에서 점진적으로 분리한다.
- TTS 도메인 코드는 `services/tts` 아래로 모은다.
- 여러 모델/아키텍처가 공존할 수 있게 플러그인형 디렉터리 구조를 채택한다.
- 공통 평가, 레지스트리, 런타임, 스키마는 `platform/` 아래에 둔다.
- 운영형 메인라인과 연구형 브랜치를 코드 구조에서 분리한다.

## 3. 권장 최상위 구조

```text
ai_workflow/
├── platform/
│   ├── common/
│   ├── evaluation/
│   ├── registry/
│   └── runtime/
├── services/
│   └── tts/
│       ├── frontends/
│       ├── representations/
│       ├── planners/
│       ├── generators/
│       ├── speaker_encoders/
│       ├── decoders/
│       ├── samplers/
│       ├── recipes/
│       └── runtime_profiles/
├── schemas/
├── specs/
│   └── eval_gates/
├── policies/
├── config/
├── data/
├── docs/
├── scripts/
├── src/
└── tests/
```

## 4. 디렉터리별 역할

### 4.1. `platform/common`
- 공통 dataclass
- config loader
- shape/type validators
- shared logging/tracing helpers
- reproducibility helpers

### 4.2. `platform/evaluation`
- 오프라인 평가 러너
- 회귀 평가 세트 로더
- metric adapters
- promotion gate runner

### 4.3. `platform/registry`
- architecture registry client
- model/service release metadata
- artifact manifest handlers
- promotion state machine

### 4.4. `platform/runtime`
- runtime profile loader
- streaming helpers
- batching/caching abstractions
- inference runtime orchestration

### 4.5. `services/tts/frontends`
- text normalization
- grapheme/jamo/phoneme encoding
- style tokens
- speaker metadata adapters

### 4.6. `services/tts/representations`
- mel representation
- codec token representation
- factorized latent representation
- tokenizer metadata and adapters

### 4.7. `services/tts/planners`
- semantic planner
- prosody planner
- text-to-plan encoders

### 4.8. `services/tts/generators`
- flow matching generator
- DiT-style generator
- chunk-aware streaming generator
- research generators

### 4.9. `services/tts/speaker_encoders`
- learnable speaker encoder
- style encoder
- prompt-based conditioning adapters

### 4.10. `services/tts/decoders`
- waveform decoder
- codec decoder adapter
- vocoder adapter

### 4.11. `services/tts/samplers`
- offline sampler
- reduced-step sampler
- streaming sampler
- distilled runtime sampler

### 4.12. `services/tts/recipes`
- 학습 레시피 조합
- loss recipe
- stage별 optimizer/scheduler/policy

### 4.13. `services/tts/runtime_profiles`
- `base`
- `streaming`
- `premium`
- `research`

## 5. 현재 저장소에서의 점진적 매핑

### 현재 `src/` 기준 이동 방향
- `src/data.py` -> `services/tts/frontends/` + `platform/common/`
- `src/codec.py` -> `services/tts/representations/` 또는 `services/tts/decoders/`
- `src/model.py` -> `services/tts/planners/` + `services/tts/generators/`
- `src/infer.py` -> `platform/runtime/` + `services/tts/samplers/`
- `src/train.py` -> `services/tts/recipes/` + `platform/registry/`
- `src/evaluate.py`, `src/validator.py` -> `platform/evaluation/`
- `src/serve.py` -> `platform/runtime/` 또는 차후 gateway worker

## 6. 권장 파일 예시

```text
services/tts/
├── frontends/
│   ├── korean_text_frontend.py
│   ├── phoneme_encoder.py
│   └── text_condition.py
├── representations/
│   ├── base.py
│   ├── codec_factorized_rep.py
│   ├── scalar_latent_rep.py
│   └── metadata.py
├── planners/
│   ├── base.py
│   ├── transformer_conformer_planner.py
│   └── semantic_prosody_plan.py
├── generators/
│   ├── base.py
│   ├── flow_matching_dit.py
│   ├── chunk_aware_flow.py
│   └── registry.py
├── speaker_encoders/
│   ├── base.py
│   ├── learnable_speaker_encoder.py
│   └── style_encoder.py
├── decoders/
│   ├── base.py
│   ├── codec_decoder.py
│   └── waveform_vocoder.py
├── samplers/
│   ├── offline_sampler.py
│   ├── streaming_sampler.py
│   └── distilled_sampler.py
├── recipes/
│   ├── base_recipe.py
│   ├── pretrain_flow_matching.py
│   ├── posttrain_reward_opt.py
│   └── config_adapter.py
└── runtime_profiles/
    ├── base.yaml
    ├── streaming.yaml
    ├── premium.yaml
    └── research.yaml
```

## 7. 코드 레벨 규칙
- `base.py`는 반드시 인터페이스 또는 추상 계약만 담는다.
- `registry.py`는 구현 선택을 문자열/설정 기반으로 로드한다.
- `recipes/`는 학습 단계를 조합하는 역할만 하고, 모델 로직은 소유하지 않는다.
- `runtime_profiles/`는 배포 성격에 맞는 샘플링/캐시/스트리밍 옵션만 정의한다.

## 8. 메인라인/리서치 분리 규칙
- 메인라인 구현 파일은 운영 반영 후보만 포함한다.
- 실험적 구현은 파일명 또는 하위 디렉터리로 구분한다.
- 예시:
  - `flow_matching_dit.py`는 메인라인
  - `exp_tokenizer_free_latent.py`는 연구 전용

## 9. 테스트 구조 권장안

```text
tests/
├── unit/
│   ├── test_frontends.py
│   ├── test_representations.py
│   ├── test_planners.py
│   └── test_generators.py
├── integration/
│   ├── test_tts_pipeline_base.py
│   ├── test_tts_pipeline_streaming.py
│   └── test_registry_and_eval_gate.py
└── regression/
    ├── test_pronunciation_regression.py
    ├── test_speaker_similarity_regression.py
    └── test_runtime_profile_regression.py
```

## 10. 이번 초안에서 실제 생성된 디렉터리
- [platform](/Users/kchul199/gemini_project/ai_workflow/platform)
- [services/tts](/Users/kchul199/gemini_project/ai_workflow/services/tts)
- [schemas](/Users/kchul199/gemini_project/ai_workflow/schemas)
- [specs/eval_gates](/Users/kchul199/gemini_project/ai_workflow/specs/eval_gates)
- [policies](/Users/kchul199/gemini_project/ai_workflow/policies)

## 11. 다음 권장 작업
1. `base.py` 인터페이스부터 만든다.
2. `runtime_profiles/*.yaml`을 config 체계에 연결한다.
3. 현재 `src/model.py`를 planner/generator로 분리한다.
4. 평가와 승격 로직을 `platform/evaluation`, `platform/registry`로 이동한다.
