# [Checklist Example] First Candidate Promotion Checklist for RFC-001

## 1. 기본 정보
- 변경 ID: RFC-001
- 대상 서비스: korean_tts
- 대상 architecture version: v1.0.0
- 현재 승격 목표: `research -> candidate`
- 관련 registry entry:
  [tts_korean_arch_v1.0.0_candidate.json](/Users/kchul199/gemini_project/ai_workflow/platform/registry/entries/tts_korean_arch_v1.0.0_candidate.json:1)

## 2. 문서 준비
- [x] 관련 RFC가 존재한다
- [x] 아키텍처 리뷰 문서가 존재한다
- [x] 변경 범위가 명확히 문서화되었다
- [x] 배포 단위와 rollback 단위가 명확하다

증빙:
- [RFC-001 예시](/Users/kchul199/gemini_project/ai_workflow/docs/17_FIRST_RFC_EXAMPLE.md:1)
- [아키텍처 리뷰 예시](/Users/kchul199/gemini_project/ai_workflow/docs/18_FIRST_ARCHITECTURE_REVIEW_EXAMPLE.md:1)

## 3. 버전 관리
- [x] 모델 버전이 정의되었다
- [x] 데이터 버전이 정의되었다
- [x] 프롬프트/인덱스/워크플로 버전이 필요한 경우 정의되었다
- [x] architecture registry entry가 준비되었다

메모:
- 본 변경은 TTS 도메인이므로 prompt/index/workflow 버전 의존성은 없음
- architecture registry에 component version, runtime profile, recipe version 포함

## 4. 평가 게이트
- [x] 필수 오프라인 평가를 통과했다
- [x] 필수 런타임 평가를 통과했다
- [x] 필수 안정성 평가를 통과했다
- [x] 회귀 평가 세트를 통과했다
- [x] 평가 기준과 결과가 문서화되었다

증빙:
- eval gate: [tts_mainline_gate.yaml](/Users/kchul199/gemini_project/ai_workflow/specs/eval_gates/tts_mainline_gate.yaml:1)

주요 결과:
- CER: `0.086` <= `0.10`
- speaker_similarity: `0.781` >= `0.75`
- MOS proxy: `4.08` >= `4.00`
- RTF: `0.24` <= `0.30`
- p95_latency_ms: `1780` <= `2000`
- collapse_rate: `0.012` <= `0.02`

## 5. 운영 준비
- [x] 모니터링 지표가 정의되었다
- [x] 알림 조건이 정의되었다
- [x] 장애 감지 지점이 명확하다
- [x] on-call 운영자가 이해 가능한 수준으로 문서화되었다

메모:
- candidate 단계에서는 shadow benchmark 기준 alerting 사용
- mainline 승격 전 runtime_profile별 알림 기준을 별도 문서화 예정

## 6. 보안/거버넌스
- [x] 민감 데이터 영향 검토가 끝났다
- [x] 외부 API/데이터 반출 영향 검토가 끝났다
- [ ] 정책/권한 영향이 검토되었다

메모:
- zero-shot voice cloning capability는 quality gate를 통과했으나, 운영 enable 전 policy review가 추가로 필요함

## 7. 배포/롤백
- [x] candidate 승격 조건이 충족되었다
- [ ] mainline 승격 조건이 충족되었다
- [x] rollback 조건이 정의되었다
- [x] rollback 절차가 리허설되었거나 검증되었다

메모:
- 본 체크리스트는 `candidate` 승격 예시이므로 mainline 조건은 아직 미충족이 정상

## 8. 승인
- [x] Principal MLOps Architect 승인
- [x] AI Platform Lead 승인
- [x] Domain Lead 승인
- [ ] QA/Reviewer 승인

메모:
- QA는 candidate 이후 shadow benchmark 2주 관찰 후 staged 승격 단계에서 최종 승인 예정

## 9. 최종 판정
- [ ] approve
- [x] approve with conditions
- [ ] request changes
- [ ] reject

## 10. 조건/후속 액션
1. zero-shot voice cloning enable 전 policy review 완료
2. `runtime_profile=base` 기준 shadow benchmark 2주 유지
3. staged 승격 전 QA listening report 첨부
