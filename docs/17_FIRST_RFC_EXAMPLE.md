# [RFC Example] RFC-001 Migrate Mainline TTS from Hierarchical Codec LM to Factorized NAR Flow Matching

## 1. RFC 정보
- RFC ID: RFC-001
- 제목: 메인라인 TTS 아키텍처를 Hierarchical Codec LM에서 Factorized NAR Flow Matching 구조로 전환
- 작성자: AI Platform Team
- 작성일: 2026-04-20
- 상태:
  - review

## 2. 배경
- 현재 상황:
  - 현재 저장소의 메인라인은 `텍스트 -> Layer0 AR 생성 -> 나머지 codebook NAR 복원` 형태의 hierarchical codec 구조를 중심으로 설계돼 있다.
  - 이 구조는 초기 scratch 구현으로는 단순하지만, 장문 안정성, latency, zero-shot conditioning 확장성, streaming 경로 설계 측면에서 한계가 있다.

- 현재 구조의 한계:
  - AR stage가 길어질수록 latency와 오류 누적이 커진다.
  - prosody/control을 별도 factor로 분리하기 어렵다.
  - speaker/style conditioning을 확장할 때 메인 생성기와 강하게 결합된다.
  - 최신 흐름인 NAR flow matching, factorized representation, optional streaming path와 구조적 방향이 다르다.

- 이 RFC가 필요한 이유:
  - 메인라인을 최신 운영 가능한 흐름에 맞춰 정비해야 한다.
  - 이후 STT/콜봇/KMS 등 다중 AI 서비스 플랫폼 안에서 TTS를 premium/streaming profile로 확장할 수 있는 구조가 필요하다.

## 3. 문제 정의
- 해결하려는 문제:
  - 장문 품질, latency, 확장성, 아키텍처 교체 용이성 측면에서 현재 메인라인이 중장기 표준으로 부족하다.

- 문제의 증거:
  - 품질 문제:
    - long-form collapse와 pronunciation regression 가능성이 높다.
  - latency 문제:
    - AR generation은 길이에 따라 추론 시간이 직접 증가한다.
  - cost 문제:
    - 긴 추론 시 GPU 점유 시간이 커진다.
  - 운영 복잡도:
    - speaker/style control을 붙일수록 결합도가 높아진다.
  - 확장성 한계:
    - streaming profile과 premium profile을 분기하기 어렵다.

## 4. 목표와 비목표

### 목표
- 메인라인 TTS 구조를 `factorized representation + learnable speaker encoder + NAR flow matching generator` 조합으로 전환한다.
- representation, planner, generator, decoder를 인터페이스 기반으로 분리한다.
- architecture registry와 eval gate 기준으로 candidate -> mainline 승격 구조를 확립한다.
- base profile과 향후 streaming profile의 분기 지점을 아키텍처 수준에서 확보한다.

### 비목표
- 이번 RFC에서 tokenizer-free 구조를 메인라인으로 채택하지 않는다.
- 이번 RFC에서 giant LLM backbone full adoption은 하지 않는다.
- 이번 RFC에서 즉시 production rollout까지 보장하지 않는다.

## 5. 제안 내용
- 변경 제안 요약:
  - 기존 hierarchical codec LM 중심 메인라인을 `Hierarchical Factorized NAR Flow Matching TTS`로 교체한다.

- 변경 대상:
  - representation
  - planner
  - generator
  - speaker encoder
  - sampler
  - runtime
  - registry
  - evaluation

## 6. 상세 설계

### 6.1. 구조 설명
- 현재:
  - text -> AR semantic token(layer0) -> NAR acoustic layers -> codec decode

- 변경:
  - text frontend -> semantic/prosody planner -> speaker/style encoder -> NAR flow matching generator -> representation decode -> waveform decode

- 주요 차이:
  - AR first-stage를 제거하고 NAR 중심으로 전환
  - representation을 factorized 또는 semi-factorized latent로 추상화
  - speaker/style conditioning을 별도 encoder로 분리
  - sampler와 runtime profile을 독립 모듈로 운영

### 6.2. 인터페이스 변화
- 기존 인터페이스:
  - `model(p_ids, a_ids)`
  - `infer.generate(text, reference_wav=None)`

- 변경 인터페이스:
  - `TextFrontend.encode(text, metadata) -> TextCondition`
  - `SpeakerEncoder.encode(wav, transcript=None) -> SpeakerCondition`
  - `Planner.forward(TextCondition, SpeakerCondition) -> SemanticPlan`
  - `Generator.forward(SemanticPlan, SpeakerCondition, optional_prompt) -> AcousticRepresentation`
  - `SpeechRepDecoder.decode(AcousticRepresentation) -> wav`
  - `Sampler.generate(model_inputs, runtime_profile) -> AcousticRepresentation`

- 호환성:
  - 기존 `src/infer.py`는 adapter layer를 두어 점진적으로 이전한다.

### 6.3. 데이터/메타데이터 변화
- 추가되는 버전 관리 대상:
  - architecture version
  - representation version
  - runtime profile version
  - post-training recipe version

- 추가되는 스키마:
  - architecture registry entry
  - evaluation gate spec
  - runtime profile spec

### 6.4. 운영/배포 변화
- 배포 단위:
  - model version + architecture version + runtime profile version

- 롤백 단위:
  - 기존 mainline architecture registry entry 기준으로 service release rollback

- 필요한 승인:
  - Principal MLOps Architect
  - AI Platform Lead
  - TTS Domain Lead
  - QA Reviewer

## 7. 대안 검토
- 대안 A:
  - 기존 hierarchical codec LM 유지
  - 장점:
    - 현재 코드와 가장 가깝다
    - 구현 리스크가 낮다
  - 단점:
    - 최신 흐름과 거리가 있다
    - latency/streaming 확장성이 약하다

- 대안 B:
  - tokenizer-free end-to-end 구조로 바로 전환
  - 장점:
    - 장기적으로 더 단순한 표현 구조 가능
  - 단점:
    - scratch 환경에서 리스크가 너무 크다
    - 데이터/연산 요구량이 높다

- 선택 이유:
  - factorized NAR flow matching 구조가 최신성과 운영 가능성의 균형이 가장 좋다.

## 8. 리스크
- 기술 리스크:
  - representation factorization 품질이 기대만큼 나오지 않을 수 있음
- 운영 리스크:
  - 초기 메인라인 전환 시 모니터링/trace 항목이 늘어남
- 보안/거버넌스 리스크:
  - zero-shot voice cloning 품질이 좋아질수록 접근 통제 중요도 상승
- 일정 리스크:
  - planner/generator 분리 구현에 예상보다 시간이 걸릴 수 있음

## 9. 평가 계획
- 사용할 평가 게이트:
  - `tts_mainline_gate v1`

- 필수 통과 지표:
  - CER <= 0.10
  - speaker_similarity >= 0.75
  - MOS proxy >= 4.00
  - RTF <= 0.30
  - p95_latency_ms <= 2000
  - collapse_rate <= 0.02

- shadow/canary 계획:
  - 기존 mainline과 동일 eval suite에서 shadow benchmark 실행
  - candidate 상태로 2주간 회귀 평가 유지

- 성공 기준:
  - 품질/latency/운영성 중 최소 2개 축 개선
  - 필수 회귀 세트 무회귀

## 10. 마이그레이션 계획
- 단계 1:
  - `services/tts/*` 구조에 planner/generator/representation 인터페이스 도입
- 단계 2:
  - candidate architecture registry 등록 및 offline benchmark 수행
- 단계 3:
  - runtime profile 연동 후 infer/serve adapter를 새 구조로 이관

## 11. 롤백 계획
- 롤백 조건:
  - 필수 eval gate 실패
  - candidate shadow test에서 pronunciation regression 발견
  - runtime latency 또는 memory 급증

- 롤백 절차:
  - architecture registry status를 `candidate -> deprecated`로 전환
  - 기존 mainline release alias 복구
  - runtime profile 이전 버전 재지정

- 롤백 검증 방법:
  - mainline regression suite 재실행
  - previous release smoke test 재실행

## 12. 오픈 이슈
- factorized representation을 codec 기반으로 시작할지 semi-factorized latent로 시작할지 최종 확정 필요
- streaming profile용 chunk-aware flow를 1차 범위에 포함할지 여부 결정 필요

## 13. 승인
- Principal MLOps Architect: pending
- AI Platform Lead: pending
- Domain Lead: pending
- QA/Reviewer: pending
