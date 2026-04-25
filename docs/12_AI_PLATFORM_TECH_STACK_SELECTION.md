# [Tech Stack] Unified AI Platform Stack Recommendation

## 1. 목적
- 본 문서는 TTS, STT, LLM, AI 콜봇, KMS를 함께 수용할 수 있는 통합 AI 플랫폼 기술 스택 선정안을 제시한다.
- 선택 기준은 현재 코드 재사용성뿐 아니라, 멀티모델 운영, 프롬프트/인덱스 버전 관리, 실시간 서비스, 보안과 관측성을 함께 충족하는지에 둔다.

## 2. 선정 원칙
- 특정 모델 유형에 과도하게 종속되지 않아야 한다.
- 학습형 모델과 API 기반 모델을 모두 수용해야 한다.
- PromptOps, RAGOps, ModelOps를 함께 운영할 수 있어야 한다.
- 서비스 오케스트레이션과 실시간 추론을 동시에 지원해야 한다.
- 관리형 서비스 의존도를 조절할 수 있어야 한다.

## 3. 권장 스택 요약

| 영역 | 권장 선택 | 대안 | 선정 이유 |
|---|---|---|---|
| 코어 언어 | Python | Go, TypeScript 일부 병행 | ML/LLM 생태계 중심 |
| 학습 프레임워크 | PyTorch | JAX | TTS/STT/LLM fine-tuning 연속성 높음 |
| 설정 관리 | Hydra + OmegaConf | Pydantic Settings | 실험/환경 분리 강점 |
| 파이프라인 오케스트레이션 | Prefect | Dagster, Airflow | Python 친화성과 운영 난이도 균형 |
| 실험 추적 | MLflow | W&B | 모델/아티팩트/레지스트리 통합 용이 |
| 데이터 버전 관리 | DVC + Object Storage | lakeFS | 파일 기반 데이터와 특징 산출물 관리에 적합 |
| 메타데이터 DB | PostgreSQL | MySQL | 레지스트리/메타정보 관리 표준 |
| 검색 인덱스 | OpenSearch + pgvector | Elasticsearch, Milvus, Weaviate | KMS/RAG와 운영 검색 모두 수용 가능 |
| 캐시 | Redis | KeyDB | 세션, rate limit, hot cache에 적합 |
| 메시지/작업 큐 | Celery + Redis 또는 RabbitMQ | Kafka | 배치와 비동기 합성/처리에 적합 |
| API Gateway | FastAPI + Kong/NGINX | Envoy, APISIX | 현재 코드와 확장성 균형 |
| 모델 서빙 | FastAPI workers + vLLM/TGI/Bespoke workers | BentoML, Ray Serve | 모델별 서빙 특성을 분리하기 좋음 |
| 워크플로 오케스트레이터 | Temporal 또는 LangGraph 계열 | Prefect Flow only | 콜봇/agent형 서비스 상태 관리에 강함 |
| 컨테이너 | Docker | Podman | 표준 배포 단위 |
| 운영 플랫폼 | Kubernetes | ECS, Nomad | 멀티서비스, GPU, autoscaling 대응 |
| 관측성 | OpenTelemetry + Prometheus + Grafana + Loki | Datadog | 트레이스/지표/로그 통합에 적합 |
| 시크릿 관리 | Vault 또는 Cloud Secret Manager | SOPS | 외부 API 키 및 민감 설정 관리 |
| CI/CD | GitHub Actions | GitLab CI | 코드-파이프라인 연계 용이 |
| Feature Store | 선택 적용, 초기엔 미도입 | Feast | 초기 복잡도 절감 |

## 4. 핵심 설계 포인트

### 4.1. 서빙 계층 분리
- 모든 것을 단일 FastAPI에 넣기보다, 공통 Gateway와 도메인 워커를 분리하는 것이 좋다.

권장 구조:
- API Gateway
- TTS workers
- STT workers
- LLM inference workers
- Retrieval service
- Agent/Workflow orchestrator

이유:
- latency 특성과 자원 사용량이 도메인별로 크게 다르기 때문이다.

### 4.2. 레지스트리 확장
- 전통적인 Model Registry만으로는 부족하다.

권장 관리 대상:
- model artifact
- prompt pack
- retrieval index
- workflow graph
- policy pack
- evaluation suite

권장 방식:
- MLflow를 모델 레지스트리의 중심으로 쓰되, 서비스 릴리스 메타데이터는 PostgreSQL 기반 별도 registry schema로 확장한다.

### 4.3. 오케스트레이션 기술 선택
- TTS/STT처럼 단일 추론은 단순 API 서빙으로 충분하다.
- KMS/Callbot/Agent는 다단계 실행과 상태 관리가 필요하다.

권장:
- 단순 파이프라인: Prefect
- 장시간/상태ful 서비스 워크플로: Temporal 또는 LangGraph 계열 오케스트레이션

이유:
- Callbot과 KMS는 모델 추론보다 서비스 흐름 제어가 더 중요할 수 있다.

### 4.4. 검색 및 KMS 스택
- KMS는 벡터DB만으로 끝나지 않는다.

권장:
- 문서 메타검색: OpenSearch
- 벡터 검색: pgvector 또는 OpenSearch vector
- 인덱싱 파이프라인: Python workers + queue
- citation 및 ACL 필터: 별도 service layer

이유:
- 권한, 필터링, 키워드 검색, 하이브리드 검색을 모두 고려해야 한다.

### 4.5. LLM 추론 전략
- 모든 LLM을 자체 호스팅할 필요는 없다.

권장 전략:
- 초기: 외부 API + 내부 오픈소스 모델 혼합
- 중기: 비용/지연/보안 요구가 큰 업무부터 self-hosted 모델 전환

운영 시 추적 항목:
- provider
- model id
- prompt version
- token usage
- cost
- response quality eval

## 5. 도메인별 권장 스택 조합

### 5.1. TTS/STT
- PyTorch
- torchaudio
- domain-specific model workers
- MLflow
- DVC

### 5.2. LLM App
- FastAPI
- external LLM API or self-hosted LLM worker
- prompt pack registry
- OpenTelemetry tracing

### 5.3. KMS/RAG
- document ingestion workers
- OpenSearch + pgvector
- reranker/embedding service
- citation-aware answer service

### 5.4. AI Callbot
- streaming ASR
- dialogue orchestrator
- retrieval + LLM
- TTS responder
- policy/handoff engine

## 6. MVP 권장 조합

### 6.1. 1단계
- Python
- PyTorch
- Hydra
- Prefect
- MLflow
- DVC
- MinIO 또는 S3
- PostgreSQL
- FastAPI
- Redis
- Docker
- Prometheus + Grafana

### 6.2. 2단계
- Kubernetes
- OpenTelemetry
- Loki
- OpenSearch + pgvector
- Temporal 또는 LangGraph 계열
- Vault

## 7. 도입 순서
1. 공통 metadata schema 설계
2. DVC + object storage + MLflow 도입
3. TTS 파이프라인 공통화
4. Gateway와 domain worker 분리
5. Retrieval/index stack 도입
6. Prompt/workflow registry 확장
7. Tracing, cost monitoring, safety policy 강화

## 8. 현재 저장소 기준 액션 아이템
- TTS 관련 코드를 `services/tts` 개념으로 재배치할 준비를 한다.
- `platform/evaluation`, `platform/registry`, `platform/serving` 같은 공통 패키지 구조를 설계한다.
- 현재 `src.serve`는 이후 Gateway 또는 TTS worker로 분리될 수 있게 인터페이스를 단순화한다.
- 향후 STT/KMS를 넣을 수 있도록 공통 request/response schema와 trace schema를 먼저 정한다.

## 9. 최종 권장안
- 단기적으로는 `PyTorch + Hydra + DVC + Prefect + MLflow + FastAPI + PostgreSQL + Redis + Docker + Prometheus/Grafana`를 공통 기반으로 삼는다.
- 중기적으로는 `Kubernetes + OpenTelemetry + OpenSearch/pgvector + Temporal(or LangGraph 계열)`을 추가해 LLM/KMS/콜봇까지 확장한다.
- 핵심은 특정 모델 프레임워크보다 `서비스 릴리스 관리`, `오케스트레이션`, `가드레일`, `관측성`을 공통 플랫폼으로 끌어올리는 것이다.
