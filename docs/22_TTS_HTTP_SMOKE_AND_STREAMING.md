# TTS HTTP Smoke And Streaming

## 목적
- `/v1/tts` 동기 합성 API 확인
- `/v1/tts/stream` true streaming PCM16 경로 확인
- `/v1/traces/{trace_id}` trace 조회 확인

관련 SSML 예제 문서:
- [23_TTS_SSML_API_EXAMPLES.md](/Users/kchul199/gemini_project/ai_workflow/docs/23_TTS_SSML_API_EXAMPLES.md:1)

## 빠른 점검
서버 실행:

```bash
python src/serve.py
```

동기 합성:

```bash
curl -X POST http://127.0.0.1:8000/v1/tts \
  -H "Content-Type: application/json" \
  -d '{
    "request_id": "http-smoke-sync-1",
    "text": "동기 합성 API 점검 문장입니다.",
    "runtime_profile": "base",
    "output_format": "wav",
    "trace": {"trace_id": "trace-http-smoke-sync-1"}
  }'
```

true streaming:

```bash
curl -X POST http://127.0.0.1:8000/v1/tts/stream \
  -H "Content-Type: application/json" \
  -o runs/http_stream_demo.pcm \
  -d '{
    "request_id": "http-stream-1",
    "text": "실시간 PCM16 스트리밍 점검 문장입니다.",
    "runtime_profile": "streaming",
    "output_format": "pcm16",
    "stream": true,
    "trace": {"trace_id": "trace-http-stream-1"}
  }'
```

trace 조회:

```bash
curl http://127.0.0.1:8000/v1/traces/trace-http-stream-1
```

## Python 클라이언트 예시
예시 스크립트:
- [tts_pcm16_stream_client.py](/Users/kchul199/gemini_project/ai_workflow/examples/tts_pcm16_stream_client.py:1)

실행:

```bash
python examples/tts_pcm16_stream_client.py \
  --text "실시간 스트리밍 클라이언트 예시입니다." \
  --request-id "client-example-1" \
  --output-prefix "runs/client_example"
```

산출물:
- `runs/client_example.pcm`
- `runs/client_example.wav`

옵션:
- `--playback-backend auto|ffplay|sounddevice|afplay|none`
- `--playback-segment-seconds 0.6`

예시 재생:

```bash
python examples/tts_pcm16_stream_client.py \
  --text "실시간 재생까지 포함한 예시입니다." \
  --request-id "client-example-playback-1" \
  --output-prefix "runs/client_example_playback" \
  --playback-backend auto
```

`ffplay`가 있으면 stdin 기반으로 바로 재생하고, macOS에서 `ffplay`가 없으면 `afplay` 세그먼트 재생으로 fallback 합니다.
`sounddevice`가 설치돼 있으면 `ffplay`가 없어도 chunk 단위 로컬 재생을 더 부드럽게 처리할 수 있습니다.

## 실제 uvicorn E2E Smoke
실행 스크립트:
- [run_tts_e2e_smoke.py](/Users/kchul199/gemini_project/ai_workflow/scripts/run_tts_e2e_smoke.py:1)

실행:

```bash
python scripts/run_tts_e2e_smoke.py \
  --port 8010 \
  --text "실제 uvicorn 기반 E2E 스모크 테스트입니다." \
  --output-dir runs/e2e_smoke
```

candidate checkpoint로 검증:

```bash
python scripts/run_tts_e2e_smoke.py \
  --port 8010 \
  --checkpoint-path checkpoints/latest_candidate.pth \
  --model-version candidate_predeploy \
  --text "candidate 모델 E2E 스모크 테스트입니다." \
  --output-dir runs/e2e_smoke_candidate
```

스크립트가 하는 일:
- `uvicorn src.serve:app` 실행
- `/health` readiness 확인
- `/v1/tts` 동기 합성 확인
- `/v1/tts/stream` PCM16 스트리밍 확인
- `/v1/traces/{trace_id}` trace 조회 확인
- 결과를 `runs/e2e_smoke/summary.json`에 저장

## 배포 전 체크와 GitHub Actions
- [deploy.sh](/Users/kchul199/gemini_project/ai_workflow/deploy.sh:1)는 이제 품질 게이트 뒤에 `run_tts_e2e_smoke.py`를 실행한 다음에만 `checkpoints/latest_model.pth`를 갱신합니다.
- [tts-e2e-smoke.yaml](/Users/kchul199/gemini_project/ai_workflow/.github/workflows/tts-e2e-smoke.yaml:1)은 PR, main push, 수동 실행에서 E2E smoke를 수행하고 결과 artifact를 업로드합니다.

## 검증 포인트
- `/v1/tts`는 `audio_uri`, `trace_id`, `latency_ms`를 반환해야 합니다.
- `/v1/tts/stream`은 `audio/L16` content type으로 PCM16 chunk를 내려야 합니다.
- trace 파일은 기본적으로 `runs/traces/tts/<trace_id>.jsonl`에 기록됩니다.
- `/v1/traces/{trace_id}`는 요청/응답/에러 이벤트를 조회할 수 있어야 합니다.
