# [Roadmap] Unified AI Platform Roadmap and Staffing

## 1. 목적
- 본 문서는 TTS에서 시작하되, STT, LLM, AI 콜봇, KMS까지 확장 가능한 공통 AI 플랫폼 구축 로드맵과 인력 계획을 제안한다.
- 핵심은 도메인별 개별 구축이 아니라, 재사용 가능한 플랫폼을 먼저 만들고 서비스들을 순차적으로 온보딩하는 것이다.

## 2. 전략 방향
- 1단계에서는 TTS를 기준 도메인으로 삼되, 공통 계층을 먼저 설계한다.
- 2단계부터는 STT와 KMS를 온보딩해 음성/문서 계열을 함께 검증한다.
- 3단계에서는 LLM 오케스트레이션과 콜봇을 올려 실시간 대화형 AI까지 수용한다.
- 각 단계는 `공통 플랫폼 강화 -> 도메인 온보딩 -> 운영 자동화` 순으로 진행한다.

## 3. 단계별 로드맵

### Phase 0. 플랫폼 정의와 표준 수립
기간:
- 2주 ~ 3주

목표:
- 공통 AI 플랫폼 범위 정의
- 데이터/모델/프롬프트/인덱스 버전 정책 정의
- 공통 메타데이터 스키마와 릴리스 단위 정의

주요 산출물:
- 통합 PRD
- 통합 아키텍처
- 공통 레지스트리 스키마
- 공통 평가 인터페이스

### Phase 1. TTS 기반 공통 계층 구축
기간:
- 4주 ~ 6주

목표:
- TTS를 첫 도메인으로 삼아 DataOps, ModelOps, EvalOps의 공통 골격 구축

주요 작업:
- 데이터 계층 구조 표준화
- 실험 추적 및 아티팩트 관리
- 공통 배포 파이프라인 초안
- 공통 모니터링 스키마 정의

성공 기준:
- TTS 파이프라인이 공통 플랫폼 계층 위에서 실행됨
- 데이터/모델/평가 이력이 플랫폼에 남음

### Phase 2. STT 및 KMS 온보딩
기간:
- 6주

목표:
- 오디오 인식형 서비스와 문서 기반 서비스가 동일 플랫폼 위에 올라가는지 검증

주요 작업:
- STT 데이터/평가 파이프라인 추가
- KMS 문서 수집, chunking, indexing, retrieval evaluation 추가
- 레지스트리에서 model, prompt, index 동시 관리 지원

성공 기준:
- TTS 외 서비스 2종 이상이 같은 운영 체계로 관리됨

### Phase 3. LLM App 및 Callbot 오케스트레이션
기간:
- 6주 ~ 8주

목표:
- prompt/version/orchestration 중심 서비스를 플랫폼에 수용

주요 작업:
- prompt registry 또는 prompt pack 관리 도입
- workflow/agent orchestration 버전 관리
- callbot용 실시간 경로와 fallback/handoff 정책 도입
- tracing 및 비용 관측 강화

성공 기준:
- 콜봇 또는 agent형 서비스가 staging/prod 배포 체계 아래 운영됨

### Phase 4. 운영 최적화와 멀티테넌시
기간:
- 8주+

목표:
- 사업부/서비스별 격리와 정책 통제를 강화하고 운영 비용을 최적화

주요 작업:
- tenant 분리
- 권한 기반 index/prompt/policy 분리
- autoscaling 및 cost governance
- feedback-to-eval-to-retrain 루프 자동화

성공 기준:
- 복수 서비스/복수 조직이 공통 플랫폼을 안정적으로 공유

## 4. 우선순위 제안

### 우선 도메인
1. TTS
2. STT
3. KMS
4. LLM App
5. AI Callbot

이유:
- TTS와 STT는 기존 자산 활용도가 높다.
- KMS는 LLM 기반 서비스 중 비교적 구조화된 문제이므로 플랫폼 검증에 유리하다.
- Callbot은 가장 복합도가 높아 공통 계층이 어느 정도 안정화된 뒤 올리는 편이 안전하다.

## 5. 6개월 예시 일정

### 1~2개월차
- Phase 0 완료
- Phase 1 착수 및 핵심 공통 계층 구현

### 3~4개월차
- TTS 운영형 파이프라인 정비
- STT/KMS 온보딩

### 5개월차
- LLM app, prompt/version, retrieval orchestration 확장

### 6개월차
- Callbot staging 구축
- tracing, safety, cost monitoring 강화

## 6. 인력 계획

### 6.1. 최소 실행 조직
- AI Platform Lead 1명
- Principal MLOps Architect 0.5명 ~ 1명
- ML Engineer 1명
- LLM/AI Engineer 1명
- MLOps/Platform Engineer 1명
- Data Engineer 1명
- Backend Engineer 1명
- QA/AI Evaluator 0.5명
- Product Owner 0.5명

설명:
- TTS만이 아니라 KMS/콜봇까지 고려하면 최소 5~6명의 핵심 역할 분리가 필요하다.
- 초기에는 AI Platform Lead가 겸임할 수 있으나, 아키텍처 표준과 운영 승격 체계가 복잡해지면 분리하는 편이 안전하다.

### 6.2. 권장 운영 조직
- AI Platform Lead 1명
- Principal MLOps Architect 1명
- ML Engineer 2명
- LLM/AI Engineer 2명
- MLOps/Platform Engineer 2명
- Data Engineer 1명
- Backend Engineer 2명
- QA/AI Evaluator 1명
- Security/Compliance 0.5명
- Product Owner 1명

설명:
- 다중 서비스 운영을 안정화하려면 플랫폼, 모델, 서비스 오케스트레이션 역할이 분리되는 편이 좋다.
- 특히 `Principal MLOps Architect`는 연구/서비스/운영 사이의 기준선을 지키는 역할로 두는 것이 효과적이다.

## 7. 역할과 책임

### AI Platform Lead
- 플랫폼 원칙, 표준, 우선순위 정의
- 도메인별 온보딩 기준 수립

### ML Engineer
- TTS/STT 등 학습형 모델 설계 및 평가

### LLM/AI Engineer
- prompt, RAG, agent, orchestration, callbot 로직 설계

### MLOps/Platform Engineer
- 파이프라인 자동화
- 레지스트리, 배포, 모니터링, 보안 연동

### Principal MLOps Architect
- 공통 아키텍처 원칙 수립
- 승격/롤백/평가 게이트 기준 정의
- 연구 구조와 운영 구조 분리
- 서비스 릴리스 단위와 observability 표준 설계

### Data Engineer
- 오디오/문서/로그 데이터 파이프라인
- 메타데이터 및 품질 관리

### Backend Engineer
- inference gateway
- async workflow
- API/권한/운영 연동

### QA/AI Evaluator
- 평가 세트 구성
- 회귀 평가
- human review 운영

### Security/Compliance
- 개인정보, 외부 API 반출, 권한 통제, 감사 정책 검토

## 8. 주요 의사결정 포인트
- 플랫폼 중심 조직으로 갈지 서비스별 독립 운영으로 갈지
- Prompt Registry를 별도 둘지 레지스트리 확장으로 수용할지
- KMS와 Callbot의 오케스트레이터를 공통으로 가져갈지 분리할지
- 외부 LLM API와 자체 호스팅 모델의 운영 비중을 어떻게 가져갈지

## 9. 리스크와 대응

### 과도한 범위 확장 리스크
- 너무 많은 도메인을 한 번에 올리면 공통 계층도 흔들릴 수 있음

대응:
- TTS -> STT/KMS -> LLM/Callbot 순의 단계적 온보딩

### 조직 병목 리스크
- 모델 엔지니어가 플랫폼까지 겸하면 속도 저하 가능

대응:
- Platform과 Service 구현 역할 분리

### 거버넌스 리스크
- LLM/KMS/콜봇은 정책 위반 리스크가 TTS보다 높음

대응:
- Safety, PII, approval 체계를 플랫폼 기본 기능으로 내장

## 10. 추천 실행 순서
1. 공통 릴리스 단위 정의
2. 공통 레지스트리와 평가 프레임 정의
3. TTS 파이프라인을 공통화
4. STT와 KMS 온보딩
5. LLM app과 prompt/index 버전 관리 도입
6. Callbot 실시간 오케스트레이션 확장

## 11. 참고 페르소나
- 운영형 설계 리뷰와 아키텍처 기준선은 [15_PRINCIPAL_MLOPS_ARCHITECT_PERSONA.md](/Users/kchul199/gemini_project/ai_workflow/docs/15_PRINCIPAL_MLOPS_ARCHITECT_PERSONA.md:1)를 기준 문서로 활용한다.
