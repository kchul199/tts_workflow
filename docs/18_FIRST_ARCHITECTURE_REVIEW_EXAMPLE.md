# [Architecture Review Example] Review for RFC-001 Factorized NAR Flow Matching Mainline Migration

## 1. 기본 정보
- 리뷰 제목: RFC-001 메인라인 TTS 아키텍처 전환 리뷰
- 리뷰 대상 서비스/도메인: TTS
- 리뷰 일자: 2026-04-20
- 작성자: AI Platform Team
- 리뷰어: Principal MLOps Architect
- 관련 RFC: RFC-001
- 관련 architecture version: v1.0.0-candidate
- 관련 eval gate version: tts_mainline_gate v1

## 2. 변경 요약
- 무엇을 바꾸는가:
  - hierarchical codec LM 기반 구조를 factorized NAR flow matching 구조로 전환

- 왜 바꾸는가:
  - 장문 품질, latency, optional streaming 확장성, conditioning 분리 측면에서 현재 메인라인의 구조적 한계를 해소하기 위해

- 변경 범위:
  - data
  - model
  - runtime
  - observability

## 3. 현재 구조와 제안 구조

### 현재 구조
- 요약:
  - text -> AR layer0 -> NAR residual layers -> codec decoder

- 문제점:
  - 길이 증가에 따라 AR latency가 직접 증가한다.
  - speaker/style control이 메인 생성 경로와 결합된다.
  - representation 교체가 어렵다.
  - streaming path가 구조적으로 분리되지 않는다.

### 제안 구조
- 요약:
  - text frontend -> semantic/prosody planner -> speaker/style encoder -> NAR flow matching generator -> representation decode -> waveform decode

- 기대 효과:
  - AR bottleneck 제거
  - factorized conditioning 확장성 향상
  - representation/generator 교체 용이
  - base/streaming/premium profile 분기 가능

## 4. 운영 관점 핵심 질문
- 배포 단위는 무엇인가:
  - model version + architecture version + runtime profile version

- rollback 단위는 무엇인가:
  - previous mainline architecture registry entry 기준 서비스 릴리스 단위

- 어떤 구성요소 버전이 추가로 관리돼야 하는가:
  - representation version
  - planner version
  - generator version
  - sampler version
  - runtime profile version

- 장애는 어디서 가장 먼저 감지되는가:
  - eval gate failure
  - runtime p95 latency alert
  - collapse_rate regression alert

- 운영자가 추적 가능한가:
  - 가능하나 architecture registry와 runtime profile tracing이 반드시 연동돼야 한다.

- 수동 승인 지점은 어디인가:
  - candidate -> mainline 전환
  - zero-shot voice cloning capability enable 여부

## 5. 영향 분석

### 품질 영향
- 예상 개선:
  - long-form consistency
  - speaker/style conditioning 유연성
  - pronunciation 안정성

- 예상 회귀 위험:
  - representation 불안정 시 timbre fidelity 저하 가능
  - 초기 tuning 미흡 시 style adherence가 흔들릴 수 있음

- 필수 평가 세트:
  - pronunciation_regression
  - long_form_regression
  - zero_shot_voice_regression
  - numeral_date_abbreviation_regression

### 성능 영향
- latency:
  - AR 제거로 개선 기대
- throughput:
  - batch NAR path로 개선 가능
- memory:
  - generator와 representation 설계에 따라 증가 가능
- cost:
  - inference step 수에 따라 감소 가능, 초기 학습비는 증가할 수 있음

### 운영 영향
- on-call 영향:
  - trace 항목과 component version 관리가 늘어남

- 모니터링 추가 항목:
  - representation_type
  - runtime_profile
  - collapse_rate
  - first_token_latency_ms

- 배포 복잡도 변화:
  - 상승함, 대신 rollback 단위는 명확해짐

- 디버깅 난이도 변화:
  - 모듈화 덕분에 장기적으로는 낮아지나 초기에 registry discipline이 필요함

### 보안/거버넌스 영향
- 데이터 민감도 변화:
  - 동일
- 외부 API 반출 여부:
  - 없음
- 권한/정책 영향:
  - voice cloning 품질 상승 시 접근 정책 강화 필요

## 6. 대안 검토
- 대안 1:
  - 기존 구조 유지
  - 장점:
    - 개발 즉시성
  - 단점:
    - 구조 확장 한계

- 대안 2:
  - tokenizer-free로 직접 점프
  - 장점:
    - 장기 단순성 가능
  - 단점:
    - 데이터/리스크/불확실성 과다

## 7. 평가 계획
- 오프라인 평가:
  - `tts_mainline_gate v1` 전체 수행

- 런타임 평가:
  - base profile p95 latency, rtf, memory benchmark

- 안정성 평가:
  - long-form collapse
  - prompt sensitivity
  - training divergence

- shadow/canary 계획:
  - 운영 반영 전 candidate 상태에서 shadow benchmark 2주

## 8. 승격/롤백 계획
- candidate 승격 조건:
  - 오프라인 평가 기준 통과
  - architecture registry entry 등록 완료

- mainline 승격 조건:
  - 필수 gate 통과
  - 회귀 세트 무회귀
  - QA listening 승인
  - Principal MLOps Architect 승인

- rollback 트리거:
  - CER regression
  - collapse_rate 증가
  - p95 latency 20% 이상 악화

- rollback 절차:
  - previous mainline alias 복구
  - candidate status를 deprecated로 전환
  - rollback smoke test 재실행

## 9. Principal MLOps Architect 리뷰 코멘트
- 재현 가능성:
  - 좋음. architecture/version/runtime profile을 함께 관리하려는 설계 방향이 적절하다.

- 추적 가능성:
  - 가능하나 infer/serve 경로에 architecture_version, runtime_profile, representation_type 로깅을 강제해야 한다.

- 운영 복잡도:
  - 현재보다 높아지지만 구조적 확장성과 장기 운영성 측면에서 정당화 가능하다.

- 변경 영향 범위:
  - model/runtime/evaluation/registry 전반에 영향을 주므로 RFC와 승격 절차가 필수다.

- 승인 필요 여부:
  - 조건부 승인

## 10. 리뷰 결론
- 결과:
  - approve with conditions

- 조건/액션 아이템:
1. architecture registry entry를 릴리스 파이프라인에 강제 연결할 것
2. runtime_profile별 latency benchmark를 분리 기록할 것
3. zero-shot voice cloning capability는 별도 policy review 후 enable할 것
