# [PRD] Unified AI MLOps Platform

## 1. 문서 개요

### 1.1. 목적
- 본 문서는 TTS뿐 아니라 STT, LLM, AI 콜봇, KMS 기반 AI 서비스까지 포괄하는 공통 AI MLOps 플랫폼의 제품 요구사항을 정의한다.
- 목표는 모델 종류가 달라져도 데이터 관리, 학습/튜닝, 평가, 배포, 서빙, 모니터링, 거버넌스를 재사용 가능한 공통 플랫폼으로 표준화하는 것이다.

### 1.2. 배경
- TTS 전용 MLOps는 출발점으로 유효하지만, 향후 STT, LLM, RAG, 콜봇, KMS형 서비스까지 확장되면 파이프라인과 운영 도구가 서비스별로 중복될 위험이 크다.
- 특히 LLM/콜봇/KMS는 학습 데이터뿐 아니라 프롬프트, 지식베이스, 평가 세트, 대화 로그, 정책 필터, 도구 연동까지 운영 범위가 넓다.
- 따라서 초기부터 `도메인 전용 구현`과 `공통 AI 플랫폼 계층`을 분리하는 것이 장기 비용과 운영 안정성 측면에서 유리하다.

### 1.3. 비전
- 하나의 공통 플랫폼으로 여러 AI 모델과 AI 서비스를 빠르게 실험하고 안전하게 운영한다.
- 모델 중심 MLOps를 넘어, `DataOps + ModelOps + LLMOps + ServiceOps + Governance`를 통합한 운영 체계를 구축한다.

## 2. 제품 목표

### 2.1. 비즈니스 목표
- 신규 AI 서비스 출시 리드타임을 단축한다.
- 모델과 서비스가 늘어나도 운영 복잡도와 중복 비용을 통제한다.
- 품질, 보안, 정책 준수, 장애 대응을 플랫폼 레벨에서 표준화한다.

### 2.2. 플랫폼 목표
- 하나의 플랫폼에서 TTS, STT, LLM, 멀티모달 모델을 모두 관리할 수 있어야 한다.
- 학습형 모델과 API 기반 모델, 프롬프트 기반 서비스, RAG 기반 서비스가 공존 가능해야 한다.
- 서비스마다 다른 품질 평가 체계를 수용하되, 버전 관리와 승격 프로세스는 공통화해야 한다.
- AI 콜봇과 KMS처럼 오케스트레이션 중심 서비스도 동일한 배포/관측 체계 아래 운영할 수 있어야 한다.

### 2.3. 성공 지표
- 신규 AI 서비스 onboarding 기간 50% 단축
- 공통 파이프라인 재사용률 70% 이상
- 모델/프롬프트/지식베이스 변경 이력 추적률 100%
- 스테이징 검증 없는 운영 반영 건수 0%
- 장애 발생 시 원인 추적 가능 시간 30분 이내
- 주요 AI 서비스 SLO 달성률 99% 이상

## 3. 대상 범위

### 3.1. 포함 대상 모델
- TTS
- STT
- LLM
- Embedding model
- Reranker
- 분류/추출/요약 모델
- 향후 멀티모달 모델

### 3.2. 포함 대상 서비스
- 음성 합성 서비스
- 음성 인식 서비스
- AI 콜봇
- 사내/고객용 KMS AI Assistant
- RAG 기반 질의응답
- 문서 요약/분석 자동화
- 상담 요약/품질 점검 자동화

### 3.3. 제외 범위
- ERP/CRM 등 비AI 업무 시스템 자체 개발
- 일반 ITSM 전영역 자동화
- 범용 데이터 웨어하우스 전체 구축

## 4. 사용자와 이해관계자

### 4.1. 주요 사용자
- ML Engineer
- LLM Engineer
- Principal MLOps Architect
- MLOps/Platform Engineer
- Data Engineer
- Backend Engineer
- Prompt Engineer / AI Service Designer
- QA / AI Evaluator
- Security / Compliance Reviewer
- Product Owner

### 4.2. 이해관계자
- 사업부 서비스 운영팀
- 고객지원 조직
- 보안/법무 조직
- 인프라/플랫폼 조직

## 5. 핵심 문제 정의

### 5.1. 현재 문제
- 서비스별로 학습, 배포, 운영 구조가 제각각이면 재사용과 표준화가 어렵다.
- TTS/STT는 데이터 중심이고 LLM/KMS는 프롬프트 및 지식베이스 중심이라 운영 방식이 갈라질 수 있다.
- AI 콜봇은 모델 품질 외에도 대화 흐름, 실시간성, fallback, 정책 필터링이 중요해 단순 모델 배포로는 충분하지 않다.
- KMS는 문서 수집, 인덱싱, 검색 품질, 답변 신뢰도, 권한 통제가 핵심이므로 전통적인 MLOps만으로는 부족하다.

### 5.2. 해결 방향
- 공통 플랫폼을 `Data Plane`, `Model/Prompt Plane`, `Service Orchestration Plane`, `Governance Plane`, `Observability Plane`으로 분리한다.
- 도메인별 차이는 플러그인형 파이프라인과 평가 규칙으로 수용한다.
- 모델뿐 아니라 프롬프트, 지식베이스 인덱스, 도구 연결, 정책 세트를 모두 버전 관리 대상에 포함한다.

## 6. 제품 원칙
- 공통 기능은 플랫폼으로 올리고, 도메인 특화 로직만 서비스 모듈로 남긴다.
- 모델 단위가 아니라 서비스 단위 품질을 평가한다.
- 학습형 모델, 파인튜닝 모델, 프롬프트형 서비스, 외부 API 모델을 모두 같은 운영 규칙 아래 둔다.
- 운영 배포 단위는 `모델`, `프롬프트`, `인덱스`, `오케스트레이션 그래프`, `정책 설정`까지 포함한다.
- 추적성, 안전성, 롤백 가능성을 모든 변경의 기본 조건으로 둔다.

## 7. 기능 요구사항

### 7.1. 공통 데이터 관리
- raw, staging, curated, feature/index 계층을 공통 데이터 구조로 지원해야 한다.
- 오디오, 텍스트, 문서, FAQ, 통화 로그, 피드백 로그 등 다양한 데이터 타입을 수용해야 한다.
- 데이터셋은 출처, 라이선스, 사용범위, 민감도, 보존정책을 메타데이터로 가져야 한다.

### 7.2. 도메인별 데이터 파이프라인
- TTS: 음성 정제, 텍스트 정규화, alignment, codec/token 생성
- STT: 오디오 정제, segmentation, transcript 정합성 검증, 라벨 품질 검사
- LLM: instruction dataset, preference data, prompt set, eval set 관리
- KMS/RAG: 문서 수집, chunking, embedding, index 빌드, access policy 반영
- Callbot: 대화 스크립트, intent/slot, FAQ, routing rule, 음성/텍스트 로그 수집

### 7.3. 학습 및 튜닝
- 학습형 모델은 데이터 버전, 코드 버전, config 버전으로 재현 가능해야 한다.
- LLM 계열은 full training 외에 SFT, LoRA, prompt versioning, routing policy versioning을 지원해야 한다.
- 외부 API 모델 사용 시에도 모델 버전, provider 설정, prompt template, tool binding 정보를 기록해야 한다.

### 7.4. 평가 및 검증
- 플랫폼은 공통 평가 실행기를 제공해야 한다.
- 서비스별 평가 예시는 다음과 같다.
- TTS: CER/WER, MCD, speaker similarity, latency
- STT: WER/CER, domain keyword accuracy, diarization accuracy, latency
- LLM: task accuracy, groundedness, hallucination rate, tool success rate, cost per request
- Callbot: first-call resolution proxy, fallback rate, turn success rate, intent accuracy, silence timeout
- KMS: retrieval precision, grounded answer rate, citation accuracy, permission leakage rate
- 모든 운영 반영 전에는 회귀 평가 세트와 smoke test를 통과해야 한다.

### 7.5. 버전 관리 대상
- dataset version
- feature version
- model artifact version
- prompt version
- orchestration workflow version
- retrieval index version
- evaluation suite version
- policy/rule version

### 7.6. 모델/서비스 레지스트리
- 레지스트리는 모델만이 아니라 AI 서비스 구성요소 전체를 관리해야 한다.
- 최소 상태는 `draft`, `candidate`, `staging`, `production`, `archived`를 지원해야 한다.
- 하나의 서비스 릴리스는 다음 조합을 참조할 수 있어야 한다.
  - model version
  - prompt pack version
  - index version
  - policy version
  - tool binding version

### 7.7. 서빙 및 오케스트레이션
- 온라인 API와 비동기 배치 작업을 모두 지원해야 한다.
- 실시간 서비스는 low-latency 경로와 fallback 경로를 분리해야 한다.
- 콜봇은 ASR, NLU/LLM, KMS 검색, 정책 필터, TTS 응답 생성이 파이프라인으로 연결되어야 한다.
- KMS는 질의, 검색, rerank, 답변 생성, citation 구성, 권한 필터링을 서비스 체인으로 실행해야 한다.

### 7.8. 운영 및 모니터링
- 요청 단위 trace를 통해 데이터, 모델, 프롬프트, 인덱스, 응답, 비용, 오류를 추적할 수 있어야 한다.
- 서비스별 latency, success rate, fallback rate, token usage, GPU utilization, cache hit, search hit, answer accept rate를 관측해야 한다.
- 사용자 피드백과 운영 이슈를 다음 평가 세트와 재학습 우선순위로 연결해야 한다.

### 7.9. 보안 및 거버넌스
- 역할 기반 접근 제어를 지원해야 한다.
- PII, 녹취 데이터, 사내 문서 등 민감 데이터는 분류 및 마스킹 정책을 적용해야 한다.
- 외부 모델 API 사용 시 데이터 전송 정책과 감사 로그를 남겨야 한다.
- 콜봇과 KMS는 민감 응답 차단, 금칙어, 정책 위반 탐지, human handoff 조건을 지원해야 한다.

## 8. 비기능 요구사항

### 8.1. 확장성
- 새로운 모델 도메인을 추가할 때 공통 인프라를 바꾸지 않고 플러그인처럼 온보딩 가능해야 한다.

### 8.2. 재현성
- 실험과 운영 반영에 사용된 모든 구성요소 버전을 재현 가능해야 한다.

### 8.3. 신뢰성
- 장애 시 서비스 단위 또는 구성요소 단위로 빠르게 롤백할 수 있어야 한다.

### 8.4. 성능
- 실시간 음성/대화형 서비스는 엄격한 latency budget을 가져야 한다.
- 배치형 KMS/문서 처리 서비스는 Throughput과 비용 최적화를 우선할 수 있어야 한다.

### 8.5. 운영성
- 공통 대시보드에서 모델 운영과 서비스 운영을 함께 확인할 수 있어야 한다.

## 9. KPI 체계

### 9.1. 플랫폼 KPI
- 플랫폼 재사용률
- 서비스 온보딩 기간
- 자동 평가 커버리지
- 운영 변경 추적률
- 평균 롤백 시간

### 9.2. 서비스 KPI
- TTS: MOS proxy, CER, latency
- STT: WER, keyword recall, latency
- LLM: groundedness, hallucination rate, tool success, cost
- Callbot: containment rate, handoff rate, resolution proxy, latency
- KMS: retrieval precision, citation accuracy, answer acceptance

## 10. 단계별 적용 전략

### Phase 1
- TTS를 첫 번째 도메인으로 안정화
- 공통 데이터 구조, 공통 레지스트리, 공통 평가 파이프라인 설계

### Phase 2
- STT와 KMS를 추가 온보딩
- 문서 인덱싱, 검색 평가, STT 평가 파이프라인 도입

### Phase 3
- LLM 기반 오케스트레이션 서비스와 콜봇을 통합
- prompt/version/tool routing까지 레지스트리 관리 범위 확장

### Phase 4
- 멀티모달 확장
- 비용 최적화, 트래픽 기반 라우팅, 정책 자동화 강화

## 11. 오픈 이슈
- 레지스트리를 모델 중심으로 둘지 서비스 릴리스 중심으로 확장할지 최종 결정 필요
- MLflow 중심 운영과 별도 Prompt Registry 도입 여부 결정 필요
- KMS의 문서 권한 체계와 검색 인덱스 분리 전략 결정 필요
- 콜봇 운영 시 PSTN/CTI/상담시스템 연동 범위 결정 필요
