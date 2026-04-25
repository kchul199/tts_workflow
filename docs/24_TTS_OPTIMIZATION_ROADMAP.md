# Roadmap: TTS Inference Performance Optimization

이 문서는 Flow-Matching 기반 TTS 시스템의 추론 성능을 최적화하고 실시간 서비스 가능성을 극대화하기 위한 단계별 기술 로드맵을 정의합니다.

## Phase 1: Efficient Sampling & Architecture Refinement (현재 ~ 1개월)
- **목표:** 품질 저하 없이 RTF(Real-Time Factor)를 0.5 이하로 단축.
- **핵심 과제:**
    - **Sampler Optimization:** `OfflineReducedStepSampler`에 Midpoint, Heun, 혹은 4차 Runge-Kutta solver 적용.
    - **KV-Caching:** `TransformerConformerPlanner` 추론 시 self-attention key/value 캐싱 구현.
    - **Flash Attention:** DiT Generator 내 Attention 연산에 `torch.nn.functional.scaled_dot_product_attention` (Flash Attention 2) 강제 적용.

## Phase 2: Consistency Distillation (1개월 ~ 3개월)
- **목표:** 1~2 스텝 추론으로 "Single-step Synthesis" 달성.
- **핵심 과제:**
    - **Distillation Pipeline:** `src/train.py`에 Consistency Training 로직 추가. Flow-matching의 궤적(Trajectory)을 학습하여 단일 매핑 함수 도출.
    - **Latent-based Refinement:** Codec latent 공간에서의 직접적인 예측을 통한 디코딩 효율 극대화.
    - **Streaming Glitch Mitigation:** 스트리밍 추론 시 청크 간 위상(Phase) 연속성을 보장하는 윈도우 함수 최적화.

## Phase 3: Hardware-Aware Deployment (3개월 이후)
- **목표:** 모바일 및 엣지 디바이스에서도 고품질 TTS 서빙 가능.
- **핵심 과제:**
    - **Quantization (PTQ/QAT):** 가중치 및 활성 함수 양자화를 통한 모델 경량화.
    - **Deployment Frameworks:** TensorRT, CoreML, 혹은 ONNX Runtime으로의 최적화된 모델 익스포트.
    - **Speculative Decoding:** 저사양 모델과 고사양 DiT를 조합하여 추론 속도와 품질의 균형 달성.

---
**Senior TTS Architect's Note:**
Flow-matching은 기존의 Diffusion보다 궤적이 직선에 가까워 증류(Distillation) 효율이 매우 높습니다. Phase 2의 성공이 상용 수준의 지연 시간(Latency)을 달성하는 핵심 열쇠가 될 것입니다.
