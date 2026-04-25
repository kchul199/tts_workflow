# Platform Package

공통 AI/TTS 플랫폼 계층을 위한 디렉터리입니다.

- `common/`: 공통 타입, config, validator, logging
- `evaluation/`: metric runner, gate runner, regression evaluation
- `registry/`: architecture/model/service registry
- `runtime/`: runtime profile, batching, streaming, inference orchestration
- `runtime/environments/`: staging/prod 활성 릴리스 manifest
- `runtime/promotions/`: 승격 이력 record
- `service_catalog/`: TTS/STT/LLM/Callbot/KMS 서비스 카탈로그
