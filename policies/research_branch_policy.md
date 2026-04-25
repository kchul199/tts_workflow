# Research Branch Policy

## 1. 목적
- 본 문서는 TTS 아키텍처 연구 브랜치를 운영할 때의 규칙을 정의한다.
- 목표는 최신 트렌드를 빠르게 검증하되, 메인라인 안정성과 운영 품질을 훼손하지 않도록 하는 것이다.

## 2. 적용 대상
- representation 교체 실험
- planner/generator backbone 교체 실험
- speaker encoder 교체 실험
- sampler/streaming runtime 실험
- RL or preference optimization 실험
- tokenizer-free 또는 LLM adapter 연구

## 3. 브랜치 종류

### 3.1. 메인 브랜치
- `main`
- 운영 후보와 문서 표준의 기준선

### 3.2. 연구 브랜치
- 네이밍:
  - `research/rep-*`
  - `research/gen-*`
  - `research/spk-*`
  - `research/runtime-*`
  - `research/posttrain-*`

예시:
- `research/rep-scalar-latent-v1`
- `research/gen-chunk-aware-flow-v2`

### 3.3. 승격 브랜치
- 네이밍:
  - `candidate/arch-*`

예시:
- `candidate/arch-v1.1.0`

## 4. 연구 브랜치 시작 조건
- 아래 항목 중 최소 하나를 만족해야 한다.
- 최근 6~12개월 내 반복적으로 등장한 기술 트렌드
- 현재 메인라인의 명확한 품질/비용/지연 병목
- 신규 사업 요구사항
  - streaming
  - stronger zero-shot voice cloning
  - premium long-form quality

## 5. 필수 등록 정보
- 모든 연구 브랜치는 시작 시 아래를 기록해야 한다.
- 목표
- 가설
- 교체 대상 슬롯
- 비교 기준 메인라인 버전
- 사용 데이터 버전
- 평가 세트 버전
- 종료 조건

권장 위치:
- architecture registry entry
- 실험 추적 시스템
- 브랜치 루트의 간단한 `README.md`

## 6. 연구 브랜치 규칙
- 한 브랜치에서는 가능한 한 한 축만 바꾼다.
- 예:
  - tokenizer만 바꾸기
  - generator만 바꾸기
  - speaker encoder만 바꾸기

- 동시에 여러 축을 바꾸는 경우는 아래 둘 중 하나여야 한다.
- 사전 승인된 대형 실험
- 이전 단일 축 실험이 이미 효과를 보인 후 결합 검증

## 7. 코드 구조 규칙
- 메인라인 파일을 직접 덮어쓰지 않는다.
- 연구 구현은 이름으로 구분한다.

예시:
- `services/tts/generators/flow_matching_dit.py`
- `services/tts/generators/exp_chunk_aware_flow.py`

- 실험 코드가 메인라인 공용 인터페이스를 깨면 안 된다.
- 공용 인터페이스를 바꿔야 할 정도라면 먼저 인터페이스 변경 RFC를 거친다.

## 8. 데이터와 평가 규칙
- 연구 브랜치도 메인라인과 동일한 고정 평가셋을 반드시 포함해야 한다.
- 필수 평가:
  - pronunciation regression
  - long-form regression
  - zero-shot voice regression
  - runtime profile regression

- 선택 평가:
  - streaming regression
  - premium narration regression
  - emotional style regression

## 9. 병합 금지 조건
- 다음 중 하나라도 충족하면 `main` 병합 금지
- 필수 지표 하락
- 발음 정확도 저하
- long-form collapse 증가
- 운영 지연시간 급증
- 디버깅 난이도 과도 상승
- 재현 불가능

## 10. 후보 승격 조건
- 연구 브랜치는 아래를 만족해야 `candidate`로 승격 가능
1. 메인라인 대비 최소 한 축에서 유의미한 개선
2. 필수 평가 게이트 통과
3. 구현 복잡도와 운영 비용이 허용 범위
4. regression blocker 없음
5. ML lead 승인

## 11. 메인라인 승격 절차
1. 연구 브랜치 완료
2. architecture registry 등록
3. 오프라인 벤치마크 비교표 작성
4. 런타임/비용 비교표 작성
5. candidate 브랜치 생성
6. shadow evaluation
7. QA review
8. mainline 승격

## 12. 문서화 규칙
- 승격되거나 폐기되는 모든 연구 브랜치는 결과를 남긴다.
- 최소 기록:
  - 가설
  - 구현 차이
  - 지표 비교
  - 실패 케이스
  - 채택/폐기 사유

## 13. 운영 안정성 보호 규칙
- 운영 중인 메인라인 모델과 공유하는 설정 파일은 연구 브랜치에서 직접 수정하지 않는다.
- runtime profile과 eval gate는 버전 고정으로 테스트한다.
- 긴급 장애 기간에는 새로운 구조 실험 병합을 동결할 수 있다.

## 14. 권장 운영 습관
- 분기별로 연구 축을 2~3개 이내로 제한한다.
- representation과 generator 실험을 동시에 크게 열지 않는다.
- 먼저 작은 shadow benchmark를 통과한 실험만 대규모 학습으로 올린다.
- 연구 브랜치 종료 기준을 시작 전에 명확히 적는다.
