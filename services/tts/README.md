# TTS Service Package

트렌드 적응형 scratch TTS 모델 구현을 위한 디렉터리입니다.

- `frontends/`: text normalization, jamo/phoneme encoding
- `representations/`: speech representation/tokenizer layer
- `planners/`: semantic/prosody planning
- `generators/`: acoustic generation
- `speaker_encoders/`: speaker/style conditioning
- `decoders/`: waveform reconstruction
- `samplers/`: offline/streaming sampling
- `recipes/`: training recipes
- `runtime_profiles/`: base/streaming/premium/research runtime presets
