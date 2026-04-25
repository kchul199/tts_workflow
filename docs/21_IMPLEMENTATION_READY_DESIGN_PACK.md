# [Guide] Implementation-Ready Design Pack

## 1. 목적
- 본 문서는 남아 있던 핵심 상세 설계를 실제 구현 착수 가능한 상태로 정리한 패키지의 인덱스다.
- 대상 범위:
  - base.py 수준의 실제 인터페이스 계약
  - config 체계 세분화
  - runtime profile 상세 정의
  - registry/eval gate 자동화 규칙
  - CI/CD와 PR 체크 연결
  - 서비스 API/trace schema

## 2. 인터페이스 계약
- 공통 타입:
  [services/tts/types.py](/Users/kchul199/gemini_project/ai_workflow/services/tts/types.py:1)
- text frontend:
  [frontends/base.py](/Users/kchul199/gemini_project/ai_workflow/services/tts/frontends/base.py:1)
- representation:
  [representations/base.py](/Users/kchul199/gemini_project/ai_workflow/services/tts/representations/base.py:1)
- planner:
  [planners/base.py](/Users/kchul199/gemini_project/ai_workflow/services/tts/planners/base.py:1)
- generator:
  [generators/base.py](/Users/kchul199/gemini_project/ai_workflow/services/tts/generators/base.py:1)
- speaker encoder:
  [speaker_encoders/base.py](/Users/kchul199/gemini_project/ai_workflow/services/tts/speaker_encoders/base.py:1)
- decoder:
  [decoders/base.py](/Users/kchul199/gemini_project/ai_workflow/services/tts/decoders/base.py:1)
- sampler:
  [samplers/base.py](/Users/kchul199/gemini_project/ai_workflow/services/tts/samplers/base.py:1)
- recipe:
  [recipes/base.py](/Users/kchul199/gemini_project/ai_workflow/services/tts/recipes/base.py:1)

## 3. config 체계 세분화
- root service config:
  [korean_tts_base.yaml](/Users/kchul199/gemini_project/ai_workflow/config/tts/services/korean_tts_base.yaml:1)
- component configs:
  [frontends](/Users/kchul199/gemini_project/ai_workflow/config/tts/frontends)
  [representations](/Users/kchul199/gemini_project/ai_workflow/config/tts/representations)
  [planners](/Users/kchul199/gemini_project/ai_workflow/config/tts/planners)
  [generators](/Users/kchul199/gemini_project/ai_workflow/config/tts/generators)
  [speaker_encoders](/Users/kchul199/gemini_project/ai_workflow/config/tts/speaker_encoders)
  [decoders](/Users/kchul199/gemini_project/ai_workflow/config/tts/decoders)
  [samplers](/Users/kchul199/gemini_project/ai_workflow/config/tts/samplers)
  [recipes](/Users/kchul199/gemini_project/ai_workflow/config/tts/recipes)

## 4. runtime profile 상세 정의
- base:
  [base.yaml](/Users/kchul199/gemini_project/ai_workflow/config/tts/runtime_profiles/base.yaml:1)
- streaming:
  [streaming.yaml](/Users/kchul199/gemini_project/ai_workflow/config/tts/runtime_profiles/streaming.yaml:1)
- premium:
  [premium.yaml](/Users/kchul199/gemini_project/ai_workflow/config/tts/runtime_profiles/premium.yaml:1)
- research:
  [research.yaml](/Users/kchul199/gemini_project/ai_workflow/config/tts/runtime_profiles/research.yaml:1)

## 5. registry/eval gate 자동화 규칙
- automation rules:
  [registry_eval_automation_rules.yaml](/Users/kchul199/gemini_project/ai_workflow/specs/automation/registry_eval_automation_rules.yaml:1)
- registry schema:
  [architecture_registry.schema.json](/Users/kchul199/gemini_project/ai_workflow/schemas/architecture_registry.schema.json:1)
- eval gate schema:
  [eval_gate.schema.json](/Users/kchul199/gemini_project/ai_workflow/schemas/eval_gate.schema.json:1)
- registry example entry:
  [tts_korean_arch_v1.0.0_candidate.json](/Users/kchul199/gemini_project/ai_workflow/platform/registry/entries/tts_korean_arch_v1.0.0_candidate.json:1)

## 6. CI/CD와 PR 체크 연결
- asset validation script:
  [validate_architecture_assets.py](/Users/kchul199/gemini_project/ai_workflow/scripts/validate_architecture_assets.py:1)
- PR governance check:
  [check_pr_governance.py](/Users/kchul199/gemini_project/ai_workflow/scripts/check_pr_governance.py:1)
- GitHub Actions workflow:
  [architecture-governance-checks.yaml](/Users/kchul199/gemini_project/ai_workflow/.github/workflows/architecture-governance-checks.yaml:1)

## 7. 서비스 API/trace schema
- inference request:
  [tts_inference_request.schema.json](/Users/kchul199/gemini_project/ai_workflow/schemas/tts_inference_request.schema.json:1)
- inference response:
  [tts_inference_response.schema.json](/Users/kchul199/gemini_project/ai_workflow/schemas/tts_inference_response.schema.json:1)
- trace event:
  [tts_trace_event.schema.json](/Users/kchul199/gemini_project/ai_workflow/schemas/tts_trace_event.schema.json:1)

## 8. 중요 참고 사항
- top-level `platform/` 디렉터리는 registry/spec artifact 저장 용도로 사용하고 있다.
- Python import 경로로 `platform.*`를 사용하면 표준 라이브러리 `platform`과 충돌할 수 있으므로, 실제 인터페이스 코드는 `services/tts/*` 아래에 두었다.
- 향후 공통 Python 패키지가 커지면 `ai_platform/` 또는 `platform_core/` 같은 별도 import-safe 패키지명으로 분리하는 것이 좋다.

## 9. 다음 구현 우선순위
1. 각 `base.py`에 대응하는 첫 concrete implementation 파일 생성
2. `config/tts/services/korean_tts_base.yaml`을 실제 Hydra 엔트리포인트에 연결
3. `src/infer.py`, `src/serve.py`를 request/response/trace schema에 맞게 adapter화
4. GitHub Actions workflow를 실제 PR 운영 절차에 연결
