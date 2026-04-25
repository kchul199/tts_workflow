# [Architecture] Unified AI MLOps Platform

## 1. 목적
- 본 문서는 TTS, STT, LLM, AI 콜봇, KMS 기반 AI 서비스를 함께 수용할 수 있는 공통 AI 플랫폼 아키텍처를 정의한다.
- 핵심 목표는 도메인 특화 구현을 허용하면서도, 데이터 관리, 평가, 배포, 거버넌스, 관측 체계는 공통 계층으로 표준화하는 것이다.

## 2. 아키텍처 원칙
- 공통 플랫폼과 도메인 모듈을 분리한다.
- 모델 중심 설계에서 서비스 중심 설계로 확장한다.
- 모든 운영 반영은 버전과 승인 이력을 남긴다.
- 평가와 정책 검사는 학습 직후뿐 아니라 서빙 직전과 운영 중에도 수행한다.
- 실시간 AI 서비스와 배치형 AI 서비스를 동시에 지원한다.

## 3. 상위 구조

```mermaid
flowchart TB
    subgraph DATA["Data Plane"]
        D1["Raw Data Lake<br/>audio, text, docs, call logs"]
        D2["Curation & Labeling"]
        D3["Curated Datasets"]
        D4["Feature / Embedding / Index Store"]
    end

    subgraph BUILD["Build & Experiment Plane"]
        B1["Training / Fine-tuning Pipelines"]
        B2["Prompt / Workflow Authoring"]
        B3["Evaluation Pipelines"]
        B4["Experiment Tracking"]
        B5["Model / Prompt / Index Registry"]
    end

    subgraph SERVE["Serving & Orchestration Plane"]
        S1["Inference Gateway"]
        S2["Realtime Inference Workers"]
        S3["Batch Workers"]
        S4["Agent / Workflow Orchestrator"]
        S5["Retrieval Service"]
        S6["Tool Connectors"]
    end

    subgraph GOV["Governance Plane"]
        G1["IAM / RBAC"]
        G2["Policy Guardrails"]
        G3["PII / Content Filters"]
        G4["Audit & Approval"]
    end

    subgraph OBS["Observability Plane"]
        O1["Tracing"]
        O2["Metrics / Logs"]
        O3["Cost Monitoring"]
        O4["Feedback / Drift / QA"]
    end

    D1 --> D2 --> D3 --> D4
    D3 --> B1
    D4 --> B1
    D3 --> B3
    D4 --> B3
    B1 --> B4 --> B5
    B2 --> B5
    B3 --> B5
    B5 --> S1
    S1 --> S2
    S1 --> S3
    S1 --> S4
    S4 --> S5
    S4 --> S6
    S2 --> O1
    S3 --> O1
    S4 --> O1
    O1 --> O2 --> O3 --> O4
    GOV --> B5
    GOV --> S1
    GOV --> S4
```

## 4. 도메인별 서비스 매핑

```mermaid
flowchart LR
    TTS["TTS Service"] --> GW["Inference Gateway"]
    STT["STT Service"] --> GW
    LLM["LLM App / Agent"] --> GW
    CALL["AI Callbot"] --> GW
    KMS["KMS AI Assistant"] --> GW

    GW --> R1["Realtime Model Workers"]
    GW --> ORCH["Workflow Orchestrator"]
    ORCH --> RET["Retrieval Service"]
    ORCH --> TOOL["Enterprise Tool Connectors"]

    R1 --> M1["TTS Models"]
    R1 --> M2["STT Models"]
    R1 --> M3["LLM / Embedding / Reranker"]
```

## 5. 계층별 상세 설명

### 5.1. Data Plane
- 도메인별 데이터는 다르지만 저장/메타데이터/정제 규칙은 공통 체계로 관리한다.
- 주요 데이터 유형:
  - TTS/STT: wav, transcript, speaker metadata
  - LLM: instruction, preference, prompt history, eval set
  - KMS: document corpus, metadata, permission map
  - Callbot: call logs, intents, FAQs, transcripts, routing rules

### 5.2. Build & Experiment Plane
- 학습형 모델과 프롬프트형 서비스를 함께 다룬다.
- 관리 대상:
  - model artifact
  - prompt template pack
  - retrieval index
  - evaluation suite
  - orchestration workflow definition

### 5.3. Serving & Orchestration Plane
- 단순 모델 추론 API를 넘어서 서비스 조합 실행을 담당한다.
- 예시:
  - TTS: text -> synthesis
  - STT: audio -> transcript
  - KMS: question -> retrieve -> rerank -> answer -> citation
  - Callbot: speech -> STT -> intent/retrieve/LLM -> policy -> TTS

### 5.4. Governance Plane
- 모든 서비스에 공통으로 적용되는 승인, 접근통제, 정책 필터, 감사 체계를 제공한다.
- 특히 콜봇/KMS는 민감 발화, 사내 문서, 개인정보에 대한 정책 검사가 중요하다.

### 5.5. Observability Plane
- 모델 지표와 서비스 지표를 함께 본다.
- 비용, latency, 품질, fallback, hallucination, retrieval miss, handoff 같은 운영 지표를 서비스 단위로 추적한다.

## 6. 서비스별 참조 흐름

### 6.1. TTS
1. text request 수신
2. voice/style/profile 로드
3. synthesis worker 실행
4. 결과 audio 반환
5. latency 및 품질 로그 기록

### 6.2. STT
1. audio request 수신
2. segmentation / VAD
3. transcription
4. post-processing / domain correction
5. transcript 반환

### 6.3. KMS
1. user query 수신
2. auth context 확인
3. retrieval / rerank
4. LLM answer generation
5. citation / permission filter 적용
6. answer + source 반환

### 6.4. AI Callbot
1. user speech 수신
2. streaming ASR
3. dialogue state / intent / retrieval / LLM orchestration
4. policy / fallback / handoff 검사
5. TTS response 생성
6. call event 및 QA trace 저장

## 7. 평가 체계 구조

```mermaid
flowchart LR
    CAND["Candidate Release"] --> EV["Evaluation Runner"]
    EV --> OFF["Offline Eval"]
    EV --> SAFE["Safety / Policy Eval"]
    EV --> PERF["Latency / Cost Benchmark"]
    EV --> REG["Registry Decision"]

    OFF --> TTS1["TTS metrics"]
    OFF --> STT1["STT metrics"]
    OFF --> LLM1["LLM task metrics"]
    OFF --> KMS1["Retrieval / groundedness metrics"]
    OFF --> CALL1["Dialogue success metrics"]
```

## 8. 권장 배포 단위
- 더 이상 `model only` 배포로 보지 않는다.
- 권장 release unit:
  - service name
  - model version
  - prompt pack version
  - index version
  - workflow/orchestrator version
  - policy version
  - environment config version

## 9. 멀티테넌시와 환경 분리
- Dev: 빠른 실험과 기능 개발
- Staging: 운영 전 통합검증
- Production: 엄격한 SLA/SLO와 승인 기반 운영
- 필요 시 business unit 또는 tenant 단위로 index, prompt, policy를 분리할 수 있어야 한다.

## 10. 현재 저장소와의 연결
- 현재 저장소의 TTS 코드는 도메인 모듈 1개로 볼 수 있다.
- 향후 구조는 다음처럼 확장하는 것이 바람직하다.

```text
ai_platform/
├── platform/
│   ├── dataops/
│   ├── evaluation/
│   ├── registry/
│   ├── serving/
│   ├── observability/
│   └── governance/
├── services/
│   ├── tts/
│   ├── stt/
│   ├── llm/
│   ├── callbot/
│   └── kms/
└── shared/
    ├── schemas/
    ├── workflows/
    └── utils/
```

## 11. 우선 설계가 필요한 항목
- 서비스 릴리스 스키마
- Prompt Registry와 Model Registry의 관계
- KMS 권한 연동 구조
- 콜봇 실시간 스트리밍 아키텍처
- 공통 평가 실행기 인터페이스
