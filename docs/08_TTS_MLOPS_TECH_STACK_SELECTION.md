# [Tech Stack] TTS MLOps Stack Recommendation

## 1. 목적
- 본 문서는 TTS MLOps 플랫폼에 필요한 기술 스택의 권장 선택안을 제시한다.
- 현재 저장소의 Python, PyTorch, Hydra, FastAPI 기반 흐름을 최대한 살리면서 운영성, 확장성, 도입 난이도를 균형 있게 고려한다.

## 2. 선정 원칙
- 기존 코드베이스와 충돌이 적어야 한다.
- 데이터와 모델의 버전 관리를 명확히 지원해야 한다.
- 실험 단계에서 운영 단계로 자연스럽게 확장 가능해야 한다.
- 셀프 호스팅과 클라우드 전환 모두 가능한 구성을 우선한다.
- 팀 규모 대비 운영 복잡도가 과도하지 않아야 한다.

## 3. 권장 스택 요약

| 영역 | 권장 선택 | 대안 | 선정 이유 |
|---|---|---|---|
| 언어/런타임 | Python 3.10+ | Python 3.11+ | 현재 코드와 가장 잘 맞고 생태계가 풍부함 |
| 모델 프레임워크 | PyTorch | JAX | 현재 구현과 연속성이 높음 |
| 설정 관리 | Hydra + OmegaConf | Pydantic Settings | 실험 파라미터 관리에 강함 |
| 워크플로 오케스트레이션 | Prefect | Airflow, Dagster | ML 파이프라인 구성과 개발 생산성 균형이 좋음 |
| 실험 추적 | MLflow | W&B | self-hosted 친화적이고 registry 연계가 쉬움 |
| 모델 레지스트리 | MLflow Registry | W&B Registry, S3 manifest | 실험 추적과 통합이 자연스러움 |
| 데이터 버전 관리 | DVC | lakeFS | 파일 기반 워크플로와 궁합이 좋음 |
| 객체 스토리지 | S3 또는 MinIO | GCS, Azure Blob | 음성/모델 아티팩트 저장에 적합 |
| 메타데이터 DB | PostgreSQL | MySQL | 메타데이터 관리 표준 선택 |
| Feature/Token 저장 | Parquet + NPY/PT | WebDataset | 간단하면서도 운영 난이도 낮음 |
| 추론 API | FastAPI | BentoML, vLLM 계열 서빙 조합 | 현재 코드와 직결됨 |
| 비동기 작업 큐 | Celery + Redis | Dramatiq, RabbitMQ | 장문/배치 합성에 적합 |
| 컨테이너 | Docker | Podman | 배포 표준 |
| 오케스트레이션 플랫폼 | Kubernetes | ECS, Docker Compose | GPU 워커와 autoscaling 대응 |
| 모니터링 | Prometheus + Grafana | Datadog | 표준적이고 확장 용이 |
| 로그 수집 | Loki | ELK | 운영 비용과 복잡도 균형 |
| 알림 | Alertmanager + Slack | PagerDuty | 초기 운영에 적합 |
| CI/CD | GitHub Actions | GitLab CI | 저장소 연동과 자동화가 용이 |

## 4. 영역별 상세 선정안

### 4.1. 모델/학습 스택
권장:
- PyTorch
- torchaudio
- transformers
- Hydra

이유:
- 현재 코드베이스가 이미 PyTorch 중심이다.
- 모델 학습 코드와 추론 코드의 재사용성이 높다.
- Hydra는 실험 파라미터와 환경별 설정 분리에 강하다.

주의:
- `requirements.txt`에 `hydra-core`, `omegaconf` 등 실제 사용 의존성을 명시적으로 추가해야 한다.

### 4.2. 데이터 및 버전 관리 스택
권장:
- S3/MinIO
- DVC
- PostgreSQL

이유:
- 음성 데이터는 대용량 바이너리이므로 객체 스토리지가 적합하다.
- DVC는 파일 기반 데이터셋과 전처리 산출물의 버전 추적에 유용하다.
- PostgreSQL은 데이터셋 메타데이터, 화자 정보, 품질 리포트 저장에 적합하다.

대안:
- 데이터 규모와 브랜치 기반 실험이 커지면 lakeFS를 검토할 수 있다.

### 4.3. 워크플로 및 실험 관리
권장:
- Prefect
- MLflow

이유:
- Prefect는 Python 친화적이라 현재 스크립트 기반 파이프라인을 옮기기 쉽다.
- MLflow는 실험 로그, 아티팩트, 모델 레지스트리를 한 흐름으로 묶기 쉽다.

대안:
- 협업 중 샘플 오디오 리뷰와 대시보드가 매우 중요하면 W&B를 검토할 수 있다.

권장 판단:
- 초기 self-hosted 운영 중심이면 MLflow
- 연구 협업과 시각화 우선이면 W&B

### 4.4. 서빙 스택
권장:
- FastAPI
- Uvicorn/Gunicorn
- Redis
- Celery

이유:
- 현재 `src.serve`를 가장 자연스럽게 확장할 수 있다.
- 동기 API와 비동기 합성 작업을 분리하기 쉽다.
- 요청 검증, 인증, trace id 부여, 헬스체크 구현이 용이하다.

대안:
- 모델 패키징과 배포 단순화를 더 우선하면 BentoML을 검토할 수 있다.

### 4.5. 인프라 및 배포
권장:
- Docker
- Kubernetes
- GitHub Actions

이유:
- GPU 워커 분리, staging/prod 환경 분리, canary 배포에 유리하다.
- 향후 autoscaling이나 워커 그룹 분리에 적합하다.

대안:
- 초기에 인프라 인력이 적다면 Docker Compose 또는 단일 GPU VM에서 시작할 수 있다.

### 4.6. 관측성
권장:
- Prometheus
- Grafana
- Loki
- Alertmanager

이유:
- 서비스 지표와 인프라 지표를 함께 볼 수 있다.
- GPU 사용률, 큐 길이, API latency 같은 운영 핵심 지표에 적합하다.

## 5. 추천 아키텍처 조합

### MVP 조합
- Storage: MinIO
- Metadata: PostgreSQL
- Data Versioning: DVC
- Workflow: Prefect
- Experiment/Registry: MLflow
- Serving: FastAPI + Celery + Redis
- Deploy: Docker Compose 또는 단일 GPU VM
- Monitoring: Prometheus + Grafana

장점:
- 도입이 빠르고 현재 저장소와 맞물리기 좋다.

### 운영형 조합
- Storage: S3
- Metadata: PostgreSQL
- Data Versioning: DVC 또는 lakeFS
- Workflow: Prefect on Kubernetes
- Experiment/Registry: MLflow
- Serving: FastAPI + Celery + Redis on Kubernetes
- Deploy: GitHub Actions + Helm
- Monitoring: Prometheus + Grafana + Loki + Alertmanager

장점:
- staging/prod 분리와 autoscaling, 롤백이 수월하다.

## 6. 도입 순서
1. Python/PyTorch/Hydra 정비
2. DVC + object storage + metadata DB 도입
3. Prefect로 전처리/학습/검증 흐름 래핑
4. MLflow 실험 추적 및 registry 연동
5. FastAPI + 비동기 큐 기반 서빙 분리
6. Docker/Kubernetes 및 모니터링 도입

## 7. 현재 저장소 기준 액션 아이템
- `requirements.txt`를 실제 런타임 의존성과 맞춘다.
- `src.preprocess`, `src.train`, `src.evaluate`, `src.validator`를 파이프라인 태스크로 재구성한다.
- `src.serve`는 동기/비동기 합성 API로 분리한다.
- 데이터/모델 메타데이터 저장용 스키마를 설계한다.
- 체크포인트와 registry alias 관리 규칙을 정의한다.

## 8. 최종 권장안
- 단기적으로는 `PyTorch + Hydra + DVC + Prefect + MLflow + FastAPI + Redis/Celery + Docker + Prometheus/Grafana` 조합을 권장한다.
- 장기적으로는 Kubernetes와 S3 기반 운영형 구성으로 확장한다.
- 현재 저장소를 가장 적은 변경으로 살리면서도, 운영형 TTS MLOps로 자연스럽게 성장시킬 수 있는 선택지다.
