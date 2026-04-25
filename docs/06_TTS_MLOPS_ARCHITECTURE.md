# [Architecture] TTS MLOps Platform

## 1. 목적
- 본 문서는 TTS MLOps 플랫폼의 논리 아키텍처와 운영 흐름을 정의한다.
- 데이터 계층, 학습 파이프라인, 검증 게이트, 모델 레지스트리, 배포, 서빙, 모니터링의 연결 관계를 설명한다.

## 2. 설계 원칙
- 데이터와 모델은 각각 독립적으로 버전 관리한다.
- 실험과 운영은 같은 코드베이스를 사용하되 환경과 승격 정책으로 분리한다.
- 검증 없는 배포는 허용하지 않는다.
- 운영 중 모든 요청과 모델 버전은 추적 가능해야 한다.
- 롤백은 별도 수작업 없이 표준 절차로 수행 가능해야 한다.

## 3. 상위 아키텍처

```mermaid
flowchart LR
    A["Audio Sources<br/>studio, external corpus, internal recordings"] --> B["Raw Data Lake<br/>S3 or MinIO"]
    T["Text Sources<br/>scripts, transcripts, metadata"] --> B
    B --> C["Data Ingestion Pipeline"]
    C --> D["Data Validation & Curation<br/>audio QC, text normalization, alignment"]
    D --> E["Curated Dataset Registry"]
    E --> F["Feature / Token Builder<br/>EnCodec or model-specific features"]
    F --> G["Training Pipeline<br/>Hydra + PyTorch"]
    G --> H["Experiment Tracking<br/>MLflow or W&B"]
    G --> I["Model Artifact Store"]
    H --> J["Quality Gate Pipeline<br/>CER, WER, MCD, speaker similarity, latency"]
    I --> J
    J --> K{"Pass?"}
    K -- "No" --> L["Rejected Candidate"]
    K -- "Yes" --> M["Model Registry<br/>candidate/staging/prod"]
    M --> N["Staging Deployment"]
    N --> O["Approval Gate<br/>QA listening + smoke tests"]
    O --> P["Production Deployment"]
    P --> Q["Inference API / Batch Synthesis"]
    Q --> R["Monitoring & Alerting"]
    R --> S["Feedback / Retraining Queue"]
    S --> E
```

## 4. 런타임 배포 아키텍처

```mermaid
flowchart TB
    U["Client Apps"] --> API["API Gateway / FastAPI"]
    API --> AUTH["Auth / Rate Limit / Request Validation"]
    AUTH --> ROUTER["Inference Router"]
    ROUTER --> CACHE["Prompt / Audio Cache"]
    ROUTER --> GPU["GPU Inference Workers"]
    ROUTER --> JOB["Async Batch Queue"]
    JOB --> BATCH["Batch Synthesis Workers"]
    GPU --> MODEL["Model Volume / Registry Pull"]
    BATCH --> MODEL
    API --> META["Metadata DB"]
    GPU --> LOG["Structured Logs"]
    BATCH --> LOG
    API --> METRICS["Prometheus Metrics"]
    GPU --> METRICS
    LOG --> OBS["Grafana / Loki / Alerts"]
    METRICS --> OBS
```

## 5. 데이터 계층

### 5.1. Raw
- 원본 오디오와 원본 transcript를 저장한다.
- 수정하지 않고 보존하며, 수집 출처와 라이선스 메타데이터를 포함한다.

### 5.2. Staging
- 수집 직후 기본 검증을 통과한 데이터를 둔다.
- 포맷 변환, 샘플레이트 통일, 손상 파일 검사 결과가 포함된다.

### 5.3. Curated
- 정제, 정렬, 텍스트 정규화, 품질 검사를 통과한 학습용 데이터셋이다.
- 모델 학습과 평가에 직접 사용되는 표준 데이터 계층이다.

### 5.4. Feature
- codec token, mel, speaker embedding 등 모델 입력을 저장한다.
- 데이터셋 버전과 특징 추출 설정이 함께 기록된다.

## 6. 핵심 컴포넌트

### 6.1. Data Ingestion
- 신규 데이터 등록
- 메타데이터 스키마 검증
- 라이선스/동의 확인
- 스토리지 적재

### 6.2. Data Validation & Curation
- 음질 검사: clipping, silence ratio, SNR proxy, duration outlier
- 텍스트 정규화: 숫자, 날짜, 기호, 약어, 특수문자 규칙
- 정합성 검사: ASR 재인식, forced alignment, mismatch 탐지
- 산출물: curated manifest, 제외 리포트, 데이터 품질 리포트

### 6.3. Feature / Token Builder
- `src.preprocess` 역할을 확장한 컴포넌트
- WAV를 neural codec 토큰으로 변환
- 모델별 특징 캐시 생성
- 병렬 처리 및 재실행 지원

### 6.4. Training Pipeline
- `src.train` 역할을 확장한 컴포넌트
- 입력: curated dataset version, feature version, training config
- 출력: model artifact, sample audios, metrics, logs, config snapshot

### 6.5. Quality Gate Pipeline
- `src.evaluate`, `src.validator` 역할을 통합한 컴포넌트
- 오프라인 평가 세트 기반 자동 검증
- latency 및 resource benchmark 포함
- 결과를 레지스트리 승격 판단에 사용

### 6.6. Model Registry
- 각 모델 아티팩트의 상태를 관리한다.
- 필수 메타데이터:
  - dataset version
  - feature version
  - config hash
  - code SHA
  - metrics snapshot
  - approval status

### 6.7. Serving Layer
- `src.serve` 역할을 운영 환경에 맞게 확장
- 동기 추론 API
- 비동기 장문 합성
- 모델 warm pool 및 캐시
- 요청별 trace id와 model version 로깅

### 6.8. Observability
- 시스템 지표: CPU, GPU, 메모리, 큐 길이
- 서비스 지표: latency, success rate, error code, request volume
- 모델 지표: model version hit rate, output duration, RTF, fallback rate

## 7. 데이터 흐름

### 7.1. 수집부터 학습까지
1. 음성 및 transcript 등록
2. raw 저장소 적재
3. 포맷/품질 기본 검증
4. 정규화 및 정합성 검사
5. curated dataset version 발행
6. feature/token 생성
7. 학습 실행
8. 실험 로그 및 모델 저장

### 7.2. 학습부터 배포까지
1. 후보 모델 생성
2. 자동 품질 게이트 실행
3. 기준 통과 시 registry 등록
4. staging 배포
5. smoke test 및 청취 승인
6. production 승격
7. 운영 모니터링 및 피드백 수집

## 8. 환경 분리

### 8.1. Dev
- 로컬 실험과 기능 개발
- 소규모 샘플 데이터셋
- 빠른 반복

### 8.2. Staging
- 배포 직전 검증
- production과 유사한 인프라 구성
- 회귀 테스트와 수동 승인

### 8.3. Production
- 실제 트래픽 처리
- 엄격한 접근 통제
- autoscaling, alerting, rollback 필수

## 9. 배포 전략

### 9.1. 권장 방식
- staging -> canary -> full rollout

### 9.2. 롤백 조건
- latency 급증
- 에러율 상승
- 품질 신고 급증
- 특정 회귀 테스트 실패

### 9.3. 롤백 방식
- 이전 production model alias 재지정
- 서빙 워커 rolling restart
- 장애 보고 및 사후 분석 자동 생성

## 10. 보안 및 거버넌스
- 데이터 접근 제어는 역할 기반으로 제한한다.
- 민감한 음성 데이터와 메타데이터는 암호화 저장을 권장한다.
- voice cloning 기능은 별도 권한과 감사 로그를 둔다.
- 모델 카드와 데이터셋 카드를 유지한다.

## 11. 현재 저장소 매핑

### 현재 코드와 연결되는 역할
- [src/preprocess.py](/Users/kchul199/gemini_project/ai_workflow/src/preprocess.py:35): feature/token builder의 시작점
- [src/train.py](/Users/kchul199/gemini_project/ai_workflow/src/train.py:24): training pipeline 엔트리포인트
- [src/evaluate.py](/Users/kchul199/gemini_project/ai_workflow/src/evaluate.py:29): acoustic quality gate
- [src/validator.py](/Users/kchul199/gemini_project/ai_workflow/src/validator.py:9): semantic quality gate
- [src/serve.py](/Users/kchul199/gemini_project/ai_workflow/src/serve.py:7): inference serving layer의 시작점

## 12. 향후 상세 설계 필요 항목
- 데이터 메타데이터 스키마
- 회귀 평가 세트 정의
- 서빙 API 명세
- 모델 레지스트리 스키마
- canary 비율 및 승격 규칙
