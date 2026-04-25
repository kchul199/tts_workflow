from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterator, Optional

import numpy as np
import torch
import torchaudio
import yaml
from omegaconf import DictConfig, OmegaConf
from scipy.io import wavfile

from services.tts.checkpoints import CHECKPOINT_FORMAT_VERSION
from services.tts.decoders.codec_decoder import CodecDecoder
from services.tts.frontends.korean_text_frontend import KoreanTextFrontend
from services.tts.generators.flow_matching_dit import FlowMatchingDiTGenerator
from services.tts.planners.transformer_conformer_planner import TransformerConformerPlanner
from services.tts.representations.codec_factorized_rep import CodecFactorizedRepresentation
from services.tts.samplers.offline_sampler import OfflineReducedStepSampler
from services.tts.speaker_encoders.learnable_speaker_encoder import LearnableSpeakerEncoder
from services.tts.types import AudioBatch, RuntimeProfileConfig, TraceContext
from src.codec import CodecInterface
from src.data import KO_PHONEME_TO_ID


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _load_yaml(path: Path) -> Dict:
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_service_config(name: str = "korean_tts_base") -> Dict:
    path = _repo_root() / "config" / "tts" / "services" / f"{name}.yaml"
    return _load_yaml(path)


def load_checkpoint_bundle(checkpoint_path: str, device: torch.device) -> Optional[Dict]:
    raw_state = torch.load(checkpoint_path, map_location=device)
    if isinstance(raw_state, dict) and raw_state.get("checkpoint_format") == CHECKPOINT_FORMAT_VERSION:
        return raw_state
    return None


def build_default_model_config() -> DictConfig:
    return OmegaConf.create(
        {
            "n_phonemes": len(KO_PHONEME_TO_ID),
            "n_audio_tokens": 1024,
            "n_codebooks": 8,
            "d_model": 512,
            "s1_layers": 12,
            "s1_heads": 8,
            "s2_layers": 6,
            "s2_heads": 8,
            "max_prompt_len": 225,
            "sample_rate": 24000,
            "frame_rate": 50.0,
        }
    )


def resolve_model_config(config: Optional[DictConfig]) -> DictConfig:
    if config is None:
        return build_default_model_config()
    if hasattr(config, "model"):
        model_cfg = config.model
        if not OmegaConf.is_config(model_cfg):
            model_cfg = OmegaConf.create(model_cfg)
        if not hasattr(model_cfg, "n_phonemes"):
            model_cfg.n_phonemes = len(KO_PHONEME_TO_ID)
        if not hasattr(model_cfg, "sample_rate"):
            model_cfg.sample_rate = 24000
        if not hasattr(model_cfg, "frame_rate"):
            model_cfg.frame_rate = 50.0
        return model_cfg
    return OmegaConf.create(config)


def load_runtime_profile(name: str) -> RuntimeProfileConfig:
    profile_path = _repo_root() / "config" / "tts" / "runtime_profiles" / f"{name}.yaml"
    raw = _load_yaml(profile_path)
    return RuntimeProfileConfig(**raw)


def load_audio_batch(wav_path: str, codec: CodecInterface) -> AudioBatch:
    waveform, sample_rate = codec.load_audio(wav_path)
    return AudioBatch(
        waveform=waveform,
        sample_rate=sample_rate,
        metadata={"source_path": wav_path},
    )


def load_matching_state_dict_from_state(
    module: torch.nn.Module,
    raw_state: Dict[str, torch.Tensor],
) -> None:
    current_state = module.state_dict()
    matched_state = {}
    skipped_keys = []
    for key, value in raw_state.items():
        if key not in current_state:
            skipped_keys.append(key)
            continue
        if current_state[key].shape != value.shape:
            skipped_keys.append(key)
            continue
        matched_state[key] = value

    current_state.update(matched_state)
    module.load_state_dict(current_state)
    if skipped_keys:
        print(
            f"[Architect's Warning] {len(skipped_keys)} checkpoint keys were skipped due to shape/name mismatch."
        )


def load_matching_state_dict(module: torch.nn.Module, checkpoint_path: str, device: torch.device) -> None:
    raw_state = torch.load(checkpoint_path, map_location=device)
    if isinstance(raw_state, dict) and "state_dict" in raw_state:
        raw_state = raw_state["state_dict"]
    if not isinstance(raw_state, dict):
        raise ValueError(f"Unsupported checkpoint format: {checkpoint_path}")
    load_matching_state_dict_from_state(module, raw_state)


def load_component_checkpoint(
    components: Dict[str, torch.nn.Module],
    checkpoint_path: str,
    device: torch.device,
) -> Dict:
    raw_state = load_checkpoint_bundle(checkpoint_path, device=device)
    if isinstance(raw_state, dict) and raw_state.get("checkpoint_format") == CHECKPOINT_FORMAT_VERSION:
        for name, state_dict in raw_state.get("components", {}).items():
            if name not in components:
                continue
            load_matching_state_dict_from_state(components[name], state_dict)
        return raw_state
    raise ValueError("Unsupported structured checkpoint format.")


@dataclass
class TTSComponentStack:
    codec: CodecInterface
    frontend: KoreanTextFrontend
    representation: CodecFactorizedRepresentation
    planner: TransformerConformerPlanner
    speaker_encoder: LearnableSpeakerEncoder
    generator: FlowMatchingDiTGenerator
    decoder: CodecDecoder
    sampler: OfflineReducedStepSampler

    def synthesize(
        self,
        text: str,
        reference_wav: Optional[str] = None,
        runtime_profile_name: str = "base",
        max_len: int = 300,
        trace: Optional[TraceContext] = None,
        text_metadata: Optional[Dict[str, Any]] = None,
    ) -> AudioBatch:
        merged_text_metadata = {"runtime_profile": runtime_profile_name}
        if text_metadata:
            merged_text_metadata.update(text_metadata)
        text_condition = self.frontend.encode(text, metadata=merged_text_metadata)
        speaker_condition = None
        prompt_representation = None
        if reference_wav:
            audio = load_audio_batch(reference_wav, self.codec)
            speaker_condition = self.speaker_encoder.encode(audio)
            prompt_representation = speaker_condition.prompt_representation

        plan = self.planner.forward(text_condition, speaker_condition=speaker_condition, trace=trace)
        plan.metadata["max_len"] = max_len
        runtime_profile = load_runtime_profile(runtime_profile_name)
        representation = self.sampler.generate(
            self.generator,
            plan,
            runtime_profile=runtime_profile,
            speaker_condition=speaker_condition,
            prompt_representation=prompt_representation,
            trace=trace,
        )
        return self.decoder.decode(representation, trace=trace)

    def stream_synthesize(
        self,
        text: str,
        reference_wav: Optional[str] = None,
        runtime_profile_name: str = "streaming",
        max_len: int = 300,
        trace: Optional[TraceContext] = None,
        text_metadata: Optional[Dict[str, Any]] = None,
    ) -> Iterator[AudioBatch]:
        merged_text_metadata = {"runtime_profile": runtime_profile_name}
        if text_metadata:
            merged_text_metadata.update(text_metadata)
        text_condition = self.frontend.encode(text, metadata=merged_text_metadata)
        speaker_condition = None
        prompt_representation = None
        if reference_wav:
            audio = load_audio_batch(reference_wav, self.codec)
            speaker_condition = self.speaker_encoder.encode(audio)
            prompt_representation = speaker_condition.prompt_representation

        plan = self.planner.forward(text_condition, speaker_condition=speaker_condition, trace=trace)
        plan.metadata["max_len"] = max_len
        runtime_profile = load_runtime_profile(runtime_profile_name)

        total_frames = min(max_len, self.generator.estimate_num_frames(plan, prompt_representation))
        chunk_frames = max(
            1,
            int((runtime_profile.chunk_seconds or (1.0 / self.generator.frame_rate)) * self.generator.frame_rate),
        )
        prompt_frames = max(
            1,
            int(
                (
                    runtime_profile.overlap_seconds
                    or runtime_profile.chunk_seconds
                    or (1.0 / self.generator.frame_rate)
                )
                * self.generator.frame_rate
            ),
        )

        generated_frames = 0
        rolling_prompt = prompt_representation
        prev_audio_tail = None
        overlap_frames = int(0.1 * self.generator.sample_rate) # 100ms overlap

        while generated_frames < total_frames:
            remaining_frames = total_frames - generated_frames
            chunk_len = min(chunk_frames, remaining_frames)
            chunk_plan = type(plan)(
                content=plan.content,
                prosody=plan.prosody,
                durations=plan.durations,
                metadata=dict(plan.metadata),
            )
            chunk_plan.metadata["max_len"] = chunk_len
            chunk_representation = self.sampler.generate(
                self.generator,
                chunk_plan,
                runtime_profile=runtime_profile,
                speaker_condition=speaker_condition,
                prompt_representation=rolling_prompt,
                trace=trace,
            )
            if chunk_representation.values.size(-1) == 0:
                break

            current_audio = self.decoder.decode(chunk_representation, trace=trace)
            
            # Apply equal-power cross-fading (Hann window style)
            if prev_audio_tail is not None:
                fade_len = min(overlap_frames, current_audio.waveform.size(-1), prev_audio_tail.size(-1))
                # Phase for equal-power fade: sin^2(t) + cos^2(t) = 1
                phase = torch.linspace(0, math.pi / 2, fade_len, device=current_audio.waveform.device)
                fade_in = torch.sin(phase) ** 2
                fade_out = torch.cos(phase) ** 2
                
                current_audio.waveform[:, :fade_len] = (
                    current_audio.waveform[:, :fade_len] * fade_in + 
                    prev_audio_tail[:, -fade_len:] * fade_out
                )

            yield current_audio
            
            generated_frames += int(chunk_representation.values.size(-1))
            prompt_values = chunk_representation.values[:, :, -prompt_frames:].detach()
            prev_audio_tail = current_audio.waveform.detach()
            rolling_prompt = type(chunk_representation)(
                values=prompt_values,
                sample_rate=chunk_representation.sample_rate,
                frame_rate=chunk_representation.frame_rate,
                representation_type=chunk_representation.representation_type,
                lengths=chunk_representation.lengths,
                tokenizer_version=chunk_representation.tokenizer_version,
                metadata=dict(chunk_representation.metadata),
            )


def build_tts_stack(
    model_path: Optional[str] = None,
    device: Optional[torch.device] = None,
    config: Optional[DictConfig] = None,
) -> TTSComponentStack:
    device = torch.device(device) if device is not None else torch.device(
        "mps" if torch.backends.mps.is_available() else "cpu"
    )
    init_device = torch.device("cpu")
    model_cfg = resolve_model_config(config)
    checkpoint_bundle = None
    if model_path and Path(model_path).exists():
        checkpoint_bundle = load_checkpoint_bundle(model_path, device=init_device)
        if checkpoint_bundle and checkpoint_bundle.get("model_config"):
            model_cfg = OmegaConf.create(checkpoint_bundle["model_config"])
    codec = CodecInterface(device=device)
    representation = CodecFactorizedRepresentation(codec=codec)
    planner = TransformerConformerPlanner(model_cfg, device=init_device)
    generator = FlowMatchingDiTGenerator(model_cfg, device=init_device)
    if model_path and Path(model_path).exists():
        try:
            if checkpoint_bundle:
                for name, state_dict in checkpoint_bundle.get("components", {}).items():
                    if name == "planner":
                        load_matching_state_dict_from_state(planner, state_dict)
                    elif name == "generator":
                        load_matching_state_dict_from_state(generator, state_dict)
            else:
                raise ValueError("Legacy checkpoint")
        except ValueError:
            load_matching_state_dict(generator.model, model_path, device=init_device)
    planner.to(device)
    generator.to(device)
    planner.device = device
    generator.device = device
    return TTSComponentStack(
        codec=codec,
        frontend=KoreanTextFrontend(),
        representation=representation,
        planner=planner,
        speaker_encoder=LearnableSpeakerEncoder(representation),
        generator=generator,
        decoder=CodecDecoder(representation),
        sampler=OfflineReducedStepSampler(),
    )


def build_tts_stack_from_service_config(
    service_config_name: str = "korean_tts_base",
    model_path: Optional[str] = None,
    device: Optional[torch.device] = None,
    config: Optional[DictConfig] = None,
) -> TTSComponentStack:
    service_cfg = load_service_config(service_config_name)
    merged_cfg = config
    if merged_cfg is None:
        merged_cfg = OmegaConf.create({"service": service_cfg.get("service", {})})
    else:
        merged_cfg = OmegaConf.merge(
            OmegaConf.create({"service": service_cfg.get("service", {})}), merged_cfg
        )
    return build_tts_stack(model_path=model_path, device=device, config=merged_cfg)


def audio_batch_to_bytes(audio: AudioBatch, output_format: str = "wav") -> bytes:
    if output_format == "wav":
        buffer = io.BytesIO()
        waveform = audio.waveform.detach().cpu()
        if waveform.dim() == 2 and waveform.size(0) > 1:
            waveform = waveform.mean(dim=0, keepdim=True)
        waveform = waveform.clamp(-1.0, 1.0)
        pcm = (waveform.squeeze(0).numpy() * 32767.0).astype(np.int16)
        wavfile.write(buffer, audio.sample_rate, pcm)
        buffer.seek(0)
        return buffer.read()
    buffer = io.BytesIO()
    torchaudio.save(buffer, audio.waveform.cpu(), sample_rate=audio.sample_rate, format=output_format)
    buffer.seek(0)
    return buffer.read()


def audio_batch_to_pcm16_bytes(audio: AudioBatch) -> bytes:
    waveform = audio.waveform.detach().cpu()
    if waveform.dim() == 2 and waveform.size(0) > 1:
        waveform = waveform.mean(dim=0, keepdim=True)
    waveform = waveform.clamp(-1.0, 1.0)
    pcm = (waveform * 32767.0).to(torch.int16).transpose(0, 1).contiguous()
    return pcm.numpy().tobytes()


def save_audio_batch(audio: AudioBatch, output_path: str, output_format: str = "wav") -> None:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if output_format == "wav":
        waveform = audio.waveform.detach().cpu()
        if waveform.dim() == 2 and waveform.size(0) > 1:
            waveform = waveform.mean(dim=0, keepdim=True)
        waveform = waveform.clamp(-1.0, 1.0)
        pcm = (waveform.squeeze(0).numpy() * 32767.0).astype(np.int16)
        wavfile.write(str(path), audio.sample_rate, pcm)
        return
    torchaudio.save(str(path), audio.waveform.cpu(), sample_rate=audio.sample_rate, format=output_format)
