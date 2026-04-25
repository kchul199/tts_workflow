# Architecture Review Template

## 1. 기본 정보
- 리뷰 제목:
- 리뷰 대상 서비스/도메인:
- 리뷰 일자:
- 작성자:
- 리뷰어:
- 관련 RFC:
- 관련 architecture version:
- 관련 eval gate version:

## 2. 변경 요약
- 무엇을 바꾸는가:
- 왜 바꾸는가:
- 변경 범위:
  - data
  - model
  - prompt
  - index
  - workflow
  - runtime
  - observability

## 3. 현재 구조와 제안 구조

### 현재 구조
- 요약:
- 문제점:

### 제안 구조
- 요약:
- 기대 효과:

## 4. 운영 관점 핵심 질문
- 배포 단위는 무엇인가:
- rollback 단위는 무엇인가:
- 어떤 구성요소 버전이 추가로 관리돼야 하는가:
- 장애는 어디서 가장 먼저 감지되는가:
- 운영자가 추적 가능한가:
- 수동 승인 지점은 어디인가:

## 5. 영향 분석

### 품질 영향
- 예상 개선:
- 예상 회귀 위험:
- 필수 평가 세트:

### 성능 영향
- latency:
- throughput:
- memory:
- cost:

### 운영 영향
- on-call 영향:
- 모니터링 추가 항목:
- 배포 복잡도 변화:
- 디버깅 난이도 변화:

### 보안/거버넌스 영향
- 데이터 민감도 변화:
- 외부 API 반출 여부:
- 권한/정책 영향:

## 6. 대안 검토
- 대안 1:
  - 장점:
  - 단점:
- 대안 2:
  - 장점:
  - 단점:

## 7. 평가 계획
- 오프라인 평가:
- 런타임 평가:
- 안정성 평가:
- shadow/canary 계획:

## 8. 승격/롤백 계획
- candidate 승격 조건:
- mainline 승격 조건:
- rollback 트리거:
- rollback 절차:

## 9. Principal MLOps Architect 리뷰 코멘트
- 재현 가능성:
- 추적 가능성:
- 운영 복잡도:
- 변경 영향 범위:
- 승인 필요 여부:

## 10. 리뷰 결론
- 결과:
  - approve
  - approve with conditions
  - request changes
  - reject

- 조건/액션 아이템:
1.
2.
3.
