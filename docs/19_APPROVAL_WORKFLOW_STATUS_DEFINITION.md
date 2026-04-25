# [Definition] Approval Workflow Status Definition

## 1. 목적
- 본 문서는 AI 아키텍처 변경, RFC, candidate 승격, mainline 반영에 사용하는 승인 워크플로 상태를 정의한다.
- 목표는 문서 상태, 리뷰 상태, 평가 상태, 승격 상태를 섞지 않고 명확히 분리하는 것이다.

## 2. 상태 모델 개요
- 하나의 변경 제안은 다음 4개 축의 상태를 가진다.
- `RFC status`
- `Review status`
- `Evaluation status`
- `Promotion status`

## 3. RFC 상태

### `draft`
- 작성 중
- 아직 공식 리뷰 요청 전

### `review`
- 리뷰어 검토 중
- 수정/피드백 반영 가능

### `accepted`
- 구조 변경 방향에 원칙적으로 합의
- 구현과 평가는 계속 필요

### `rejected`
- 제안 기각

### `superseded`
- 더 최신 RFC에 의해 대체됨

## 4. 리뷰 상태

### `not_started`
- 리뷰 전

### `in_review`
- 아키텍처 리뷰 진행 중

### `changes_requested`
- 주요 수정 필요

### `approved_with_conditions`
- 조건부 승인
- 지정된 후속 작업 완료 필요

### `approved`
- 리뷰 완료

### `blocked`
- 선행 조건 미충족
  - 예: 평가 계획 부재, rollback 계획 부재

## 5. 평가 상태

### `not_started`
- 평가 미실행

### `running`
- 오프라인/런타임/안정성 평가 진행 중

### `failed`
- 필수 게이트 실패

### `passed`
- 필수 게이트 통과

### `waived`
- 예외 승인에 의해 일부 평가 면제
- 기본적으로는 사용 지양

## 6. 승격 상태

### `research`
- 실험 단계
- 운영 반영 대상 아님

### `candidate`
- 메인라인 후보
- shadow 또는 제한 검증 대상

### `staged`
- staging 환경 반영 완료

### `mainline`
- 메인라인 표준 구조

### `deprecated`
- 더 이상 신규 배포에 사용하지 않음

### `archived`
- 완전히 종료

## 7. 상태 전이 원칙

### RFC
- `draft -> review -> accepted`
- `draft/review -> rejected`
- `accepted -> superseded`

### Review
- `not_started -> in_review`
- `in_review -> changes_requested`
- `in_review -> approved_with_conditions`
- `approved_with_conditions -> approved`
- `in_review -> blocked`

### Evaluation
- `not_started -> running`
- `running -> failed`
- `running -> passed`

### Promotion
- `research -> candidate`
- `candidate -> staged`
- `staged -> mainline`
- `candidate/staged/mainline -> deprecated`
- `deprecated -> archived`

## 8. 승격 게이트 기준

### `research -> candidate`
- RFC accepted
- 아키텍처 리뷰 완료
- 최소 오프라인 평가 통과

### `candidate -> staged`
- 필수 eval gate 통과
- architecture registry entry 등록
- rollback 계획 검증

### `staged -> mainline`
- staging smoke test 통과
- QA 승인
- Principal MLOps Architect 승인
- AI Platform Lead 승인

## 9. 상태 운영 규칙
- RFC accepted가 곧 mainline 승격을 의미하지 않는다.
- review approved가 곧 evaluation passed를 의미하지 않는다.
- evaluation passed가 곧 production/mainline을 의미하지 않는다.
- status는 반드시 증빙 문서와 연결되어야 한다.

## 10. 권장 메타데이터
- change_id
- rfc_id
- architecture_version
- eval_gate_version
- current_status_by_axis
- required_approvers
- last_updated_at
- evidence_links

## 11. 실제 적용 예시
- RFC:
  - `review`
- Review:
  - `approved_with_conditions`
- Evaluation:
  - `running`
- Promotion:
  - `candidate`

해석:
- 구조 제안은 리뷰를 통과했지만 조건이 남아 있고, 평가가 아직 진행 중이며, mainline 승격 전 후보 상태라는 뜻이다.
