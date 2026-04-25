# TTS SSML API Examples

## 목적
- `POST /v1/tts`에 SSML payload를 넣는 실제 요청/응답 예시 제공
- 현재 서버가 지원하는 SSML 태그와 제약 정리
- trace 조회와 asset 경로 규칙까지 함께 안내

## 지원 범위
현재 `POST /v1/tts`, `POST /v1/tts/stream`에서 SSML을 지원합니다.

지원 태그:
- `<break>`
- `<sub alias="...">`
- `<say-as interpret-as="...">`
- `<phoneme ph="...">`
- `<mark name="...">`
- `<prosody rate="..." volume="...">`
- `<audio src="...">`
- `<voice>`, `<lang>`, `<p>`, `<s>` 구조 태그

추가 지원 속성:
- `<audio fadeIn="..." fadeOut="...">`
- `<audio mix="append|overlay" mixOverlap="...">`
- `<phoneme ph="...">`의 `ph` 값에 direct 자모 시퀀스 또는 lexicon alias 사용 가능

현재 제약:
- `<audio src>`는 로컬 파일만 지원합니다.
- 원격 URL(`http`, `https`)은 지원하지 않습니다.
- `<audio src>`는 `config/tts_serve.yaml`의 `service.ssml_asset_base_dir` 아래 경로만 허용합니다.
- 기본 asset base dir는 `assets/tts`입니다.
- `<audio mix="overlay">`는 현재 “직전까지 렌더링된 오디오 tail 위에 겹쳐 넣는 방식”입니다.
- `<phoneme>` lexicon은 `config/tts/ssml/phoneme_lexicon.yaml`에서 로드합니다.
- `GET /tts`, `GET /tts/stream`는 plain text 전용입니다.

## 선행 준비
예제의 `<audio src>`를 쓰려면 서버 기준 asset 경로 아래에 파일이 있어야 합니다.

기본 설정:

```yaml
service:
  ssml_asset_base_dir: assets/tts
  ssml_phoneme_lexicon_path: config/tts/ssml/phoneme_lexicon.yaml
```

예제에서 사용할 오디오 파일 배치 예:

```bash
mkdir -p assets/tts/chimes
# 여기에 intro.wav를 둡니다.
# 최종 경로: assets/tts/chimes/intro.wav
```

## 실제 요청 예시
아래 예시는 `<sub>`, `<phoneme>`, `<break>`, `<audio>`, `<mark>`, `<prosody>`를 한 번에 사용하는 동기 합성 요청입니다.
`<phoneme ph="data_en">`는 lexicon alias를 사용하고, `<audio>`는 overlay mix와 fade를 같이 사용합니다.

```bash
curl -X POST http://127.0.0.1:8000/v1/tts \
  -H "Content-Type: application/json" \
  -d '{
    "request_id": "ssml-demo-1",
    "input_format": "ssml",
    "ssml": "<speak><mark name=\"intro\"/>안녕하세요. <sub alias=\"티티에스\">TTS</sub> 데모를 시작합니다.<break time=\"350ms\"/><phoneme ph=\"data_en\">data</phoneme>라는 단어를 발음해 보겠습니다.<audio src=\"chimes/intro.wav\" mix=\"overlay\" mixOverlap=\"200ms\" fadeIn=\"80ms\" fadeOut=\"120ms\"/><prosody rate=\"90%\" volume=\"loud\">마지막 안내 문장입니다.</prosody></speak>",
    "runtime_profile": "base",
    "output_format": "wav",
    "trace": {
      "trace_id": "trace-ssml-demo-1"
    },
    "metadata": {
      "allow_unsupported_ssml": false
    }
  }'
```

## 성공 응답 예시
아래는 현재 구현 기준으로 기대할 수 있는 응답 형태입니다.

```json
{
  "request_id": "ssml-demo-1",
  "status": "completed",
  "model_version": "latest_model",
  "architecture_version": "v1.0.0",
  "runtime_profile": "base",
  "sample_rate": 24000,
  "audio_uri": "runs/serve_outputs/serve_ssml-demo-1.wav",
  "latency_ms": 428,
  "duration_ms": 3890,
  "trace_id": "trace-ssml-demo-1",
  "metadata": {
    "text_length": 318,
    "has_reference_audio": false,
    "runtime_profile": "base",
    "request_id": "ssml-demo-1",
    "input_format": "ssml",
    "ssml_warning_count": 0,
    "ssml_warnings": [],
    "ssml_operation_count": 8,
    "ssml_speech_segment_count": 4,
    "ssml_break_count": 1,
    "ssml_audio_insert_count": 1,
    "ssml_audio_overlay_count": 1,
    "ssml_inserted_audio_sources": [
      "/Users/kchul199/gemini_project/ai_workflow/assets/tts/chimes/intro.wav"
    ],
    "ssml_inserted_audio_events": [
      {
        "source": "/Users/kchul199/gemini_project/ai_workflow/assets/tts/chimes/intro.wav",
        "start_sample": 41280,
        "time_ms": 1720,
        "mix_mode": "overlay",
        "mix_overlap_ms": 200,
        "fade_in_ms": 80,
        "fade_out_ms": 120
      }
    ],
    "ssml_marks": [
      {
        "name": "intro",
        "sample_offset": 0,
        "time_ms": 0
      }
    ],
    "trace_path": "/Users/kchul199/gemini_project/ai_workflow/runs/traces/tts/trace-ssml-demo-1.jsonl"
  }
}
```

참고:
- `text_length`는 “실제 발화 텍스트 길이”가 아니라 들어온 SSML 문자열 길이입니다.
- `audio_uri`는 서버가 저장한 최종 WAV 경로입니다.
- `ssml_inserted_audio_sources`는 실제로 resolve된 로컬 경로입니다.
- `ssml_inserted_audio_events`에는 mix/fade와 실제 삽입 시점이 남습니다.

## trace 조회 예시
합성 후 trace를 조회하면 SSML parsing/rendering 이벤트가 들어옵니다.

```bash
curl http://127.0.0.1:8000/v1/traces/trace-ssml-demo-1
```

기대 포인트:
- `request_received`
- `ssml_parsed`
- `ssml_rendered`
- `generation_finished`
- `decode_finished`
- `response_sent`

`ssml_parsed` 이벤트의 metrics 예시:

```json
{
  "operation_count": 8,
  "speech_segment_count": 4,
  "break_count": 1,
  "mark_count": 1,
  "audio_insert_count": 1,
  "phoneme_segment_count": 1
}
```

## 실패 예시
### 1. `input_format`은 `ssml`인데 `ssml` 필드가 없는 경우

```bash
curl -X POST http://127.0.0.1:8000/v1/tts \
  -H "Content-Type: application/json" \
  -d '{
    "request_id": "ssml-invalid-1",
    "input_format": "ssml",
    "runtime_profile": "base",
    "output_format": "wav"
  }'
```

예상 결과:
- HTTP 422
- validation error 응답

### 2. `<audio src>`가 허용 base dir 밖을 가리키는 경우

예:

```xml
<speak><audio src="../outside.wav"/></speak>
```

이 경우 현재 구현은 요청을 거부합니다.

운영 권장:
- 배경음, 알림음, 고정 프롬프트 음원은 모두 `assets/tts` 아래로 정리
- 요청 payload에는 상대경로만 사용

## streaming 예시
SSML도 `POST /v1/tts/stream`으로 보낼 수 있습니다.
현재 구현은 SSML을 먼저 렌더링한 뒤 PCM16/WAV chunk로 나눠 스트리밍합니다.

```bash
curl -X POST http://127.0.0.1:8000/v1/tts/stream \
  -H "Content-Type: application/json" \
  -o runs/ssml_stream_demo.pcm \
  -d '{
    "request_id": "ssml-stream-1",
    "input_format": "ssml",
    "ssml": "<speak>스트리밍 <break time=\"200ms\"/> SSML 예시입니다.</speak>",
    "runtime_profile": "streaming",
    "output_format": "pcm16",
    "stream": true,
    "trace": {"trace_id": "trace-ssml-stream-1"}
  }'
```

## 운영 메모
- SSML 문서는 “모델 기능”보다 “서빙 오케스트레이션 기능”에 가깝습니다.
- `<phoneme>`는 frontend 토큰 override를 사용합니다.
- `<phoneme ph="data_en">`처럼 alias를 쓰면 lexicon이 먼저 해석하고, direct 자모 시퀀스면 그대로 사용합니다.
- `<audio>`는 renderer가 로컬 파일을 읽어 최종 waveform에 삽입합니다.
- `<audio mix="overlay" mixOverlap="200ms">`는 현재 오디오 tail과 겹쳐서 삽입합니다.
- `rate`는 현재 waveform 기반 후처리이므로, 추후 model-native prosody control로 바꾸는 것이 더 좋습니다.
