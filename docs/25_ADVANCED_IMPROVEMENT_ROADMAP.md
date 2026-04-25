# Roadmap: Advanced TTS Stability & Quality Polish

이 문서는 Phase 1~3 최적화를 넘어, 상용 수준의 안정성과 음질, 언어적 정확도를 확보하기 위한 고도화 로드맵을 정의합니다.

## Phase 4: Stability & Audio Polish (현재 ~ 2주)
- **LRU Cache:** `TransformerConformerPlanner`에 `max_size` 제한이 있는 LRU 캐시 적용.
- **Hann Windowing:** 스트리밍 시 청크 연결부에 등가 출력 크로스페이딩 적용.
- **Thread Safety:** 싱글톤 엔진의 추론 세션 안정성 강화.

## Phase 5: Linguistic Sophistication (2주 ~ 1개월)
- **KoG2P Integration:** 한국어 발음 규칙 엔진 도입으로 발음 정확도 향상.
- **Normalization:** 숫자, 날짜, 단위 등을 한글 발음으로 변환하는 전처리 로직 강화.
- **Prosody Control:** SSML(`break`, `prosody rate`) 지원 범위를 DiT 샘플링 단계까지 확장.

## Phase 6: Production Optimization & Quality Gate (1개월 이후)
- **Mixed-precision Quantization:** 레이어별 민감도를 고려한 최적의 양자화 전략 수립.
- **Automated MOS:** 생성된 음성의 품질을 AI 모델(DNS-MOS 등)로 자동 평가하는 파이프라인 구축.
- **Edge Deployment:** 모바일용 CoreML/NCNN 최적화 모델 익스포트.

---
**Senior MLOps Architect's Note:**
안정성은 '속도'만큼 중요합니다. 특히 캐시 관리와 연결부 노이즈 처리는 실사용자가 시스템의 신뢰도를 판단하는 가장 중요한 기준이 됩니다.
