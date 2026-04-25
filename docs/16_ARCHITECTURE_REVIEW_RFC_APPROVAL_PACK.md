# [Guide] Architecture Review, RFC, and Approval Pack

## 1. 목적
- 본 문서는 `Principal MLOps Architect` 페르소나를 기준으로 아키텍처 리뷰, RFC, 설계 승인 절차에 사용할 표준 문서 패키지를 정의한다.
- 목표는 설계 변경을 문서화하고, 운영 적합성을 평가하며, 메인라인 반영 전 필요한 승인 절차를 일관되게 수행하는 것이다.

## 2. 구성 파일
- 아키텍처 리뷰 템플릿:
  [architecture_review_template.md](/Users/kchul199/gemini_project/ai_workflow/templates/architecture/architecture_review_template.md:1)
- RFC 템플릿:
  [rfc_template.md](/Users/kchul199/gemini_project/ai_workflow/templates/rfc/rfc_template.md:1)
- 설계 승인 체크리스트:
  [design_approval_checklist.md](/Users/kchul199/gemini_project/ai_workflow/templates/checklists/design_approval_checklist.md:1)

## 3. 언제 무엇을 쓰는가

### 3.1. 아키텍처 리뷰 템플릿
- 이미 설계안이 있고, 리뷰어가 운영 관점으로 검토할 때 사용
- 질문:
  - 이 설계가 운영 가능한가
  - rollback 가능한가
  - 평가와 관측이 가능한가

### 3.2. RFC 템플릿
- 구조 변경을 제안하고 합의가 필요할 때 사용
- 질문:
  - 왜 바꾸는가
  - 무엇을 바꾸는가
  - 어떤 대안을 검토했는가
  - 어떤 위험이 있는가

### 3.3. 설계 승인 체크리스트
- mainline 반영 직전 최종 게이트로 사용
- 질문:
  - 필요한 문서가 있는가
  - 필수 평가를 통과했는가
  - 승인자와 rollback 절차가 명확한가

## 4. 권장 절차
1. 변경 필요성 식별
2. RFC 작성
3. 아키텍처 리뷰 수행
4. 평가 게이트 실행
5. 설계 승인 체크리스트 확인
6. candidate/mainline 승격

## 5. 적용 대상
- TTS/STT/LLM/KMS/콜봇 구조 변경
- representation/generator/tokenizer 교체
- prompt/index/workflow/policy 구조 변경
- 레지스트리, 평가, 배포, 서빙 계층 변경

## 6. 운영 원칙
- 구두 합의만으로 메인라인 구조를 바꾸지 않는다.
- 최신 기술 유행만으로 RFC를 통과시키지 않는다.
- rollback이 불명확한 변경은 승인하지 않는다.
- 서비스 수준 평가가 빠진 변경은 승인하지 않는다.
