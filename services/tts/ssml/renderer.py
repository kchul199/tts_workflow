from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import torch
import torch.nn.functional as F
import torchaudio
from scipy.io import wavfile

from services.tts.ssml.ir import SSMLAudio, SSMLBreak, SSMLDocument, SSMLMark, SSMLSpeechSegment
from services.tts.types import AudioBatch


def _silence(duration_ms: int, sample_rate: int) -> AudioBatch:
    n_samples = max(0, int(round((duration_ms / 1000.0) * sample_rate)))
    waveform = torch.zeros(1, n_samples, dtype=torch.float32)
    return AudioBatch(waveform=waveform, sample_rate=sample_rate, metadata={"kind": "silence"})


def _apply_volume(audio: AudioBatch, volume_db: float) -> AudioBatch:
    if volume_db == 0.0:
        return audio
    gain = float(10 ** (volume_db / 20.0))
    waveform = (audio.waveform * gain).clamp(-1.0, 1.0)
    metadata = dict(audio.metadata or {})
    metadata["volume_db"] = volume_db
    return AudioBatch(waveform=waveform, sample_rate=audio.sample_rate, lengths=audio.lengths, metadata=metadata)


def _apply_rate(audio: AudioBatch, rate_scale: float) -> AudioBatch:
    if abs(rate_scale - 1.0) < 1e-6:
        return audio

    # If the planner already handled rate, metadata will contain planner_handled_rate=True
    if audio.metadata and audio.metadata.get("planner_handled_rate"):
        return audio

    waveform = audio.waveform
    if waveform.size(-1) <= 1:
        return audio
    new_length = max(1, int(round(waveform.size(-1) / max(rate_scale, 0.1))))
    stretched = F.interpolate(
        waveform.unsqueeze(0),
        size=new_length,
        mode="linear",
        align_corners=False,
    ).squeeze(0)
    metadata = dict(audio.metadata or {})
    metadata["rate_scale"] = rate_scale
    metadata["rate_render_mode"] = "waveform_linear_interpolate"
    return AudioBatch(waveform=stretched, sample_rate=audio.sample_rate, lengths=audio.lengths, metadata=metadata)


def _apply_fade(audio: AudioBatch, fade_in_ms: int = 0, fade_out_ms: int = 0) -> AudioBatch:
    if fade_in_ms <= 0 and fade_out_ms <= 0:
        return audio
    waveform = audio.waveform.clone()
    total_samples = waveform.size(-1)
    if total_samples <= 1:
        return audio

    if fade_in_ms > 0:
        fade_in_samples = min(total_samples, max(1, int(round((fade_in_ms / 1000.0) * audio.sample_rate))))
        fade_in_curve = torch.linspace(0.0, 1.0, fade_in_samples, dtype=waveform.dtype, device=waveform.device)
        waveform[:, :fade_in_samples] *= fade_in_curve

    if fade_out_ms > 0:
        fade_out_samples = min(total_samples, max(1, int(round((fade_out_ms / 1000.0) * audio.sample_rate))))
        fade_out_curve = torch.linspace(1.0, 0.0, fade_out_samples, dtype=waveform.dtype, device=waveform.device)
        waveform[:, -fade_out_samples:] *= fade_out_curve

    metadata = dict(audio.metadata or {})
    metadata["fade_in_ms"] = fade_in_ms
    metadata["fade_out_ms"] = fade_out_ms
    return AudioBatch(waveform=waveform, sample_rate=audio.sample_rate, lengths=audio.lengths, metadata=metadata)


def _apply_pitch(audio: AudioBatch, pitch_scale: float) -> AudioBatch:
    if abs(pitch_scale - 1.0) < 1e-6:
        return audio

    waveform = audio.waveform
    if waveform.size(-1) <= 1:
        return audio

    # Calculate semitone shift for torchaudio PitchShift
    n_steps = 12.0 * np.log2(max(pitch_scale, 0.5))

    try:
        transform = torchaudio.transforms.PitchShift(
            sample_rate=audio.sample_rate,
            n_steps=n_steps,
        ).to(waveform.device)
        pitched = transform(waveform)
    except Exception as exc:
        print(f"[Architect's Warning] PitchShift failed: {exc}. Returning original.")
        return audio

    metadata = dict(audio.metadata or {})
    metadata["pitch_scale"] = pitch_scale
    metadata["pitch_render_mode"] = "torchaudio_pitch_shift"
    return AudioBatch(waveform=pitched, sample_rate=audio.sample_rate, lengths=audio.lengths, metadata=metadata)


def _mono_float_waveform(waveform: torch.Tensor) -> torch.Tensor:
    if waveform.dim() == 1:
        waveform = waveform.unsqueeze(0)
    if waveform.dim() != 2:
        raise ValueError("Expected waveform to have shape [channels, time].")
    if waveform.size(0) > 1:
        waveform = waveform.mean(dim=0, keepdim=True)
    return waveform.to(torch.float32).clamp(-1.0, 1.0)


def _resample_waveform(waveform: torch.Tensor, source_rate: int, target_rate: int) -> torch.Tensor:
    if source_rate == target_rate:
        return waveform
    if waveform.size(-1) <= 1:
        return waveform
    new_length = max(1, int(round(waveform.size(-1) * (target_rate / float(max(source_rate, 1))))))
    return F.interpolate(
        waveform.unsqueeze(0),
        size=new_length,
        mode="linear",
        align_corners=False,
    ).squeeze(0)


def _resolve_audio_src(src: str, asset_base_dir: str | Path | None) -> Path:
    parsed = urlparse(src)
    if parsed.scheme and parsed.scheme not in {"file"}:
        raise ValueError("Remote <audio> sources are not supported yet.")

    base_dir = Path(asset_base_dir or Path.cwd()).resolve()
    raw_path = Path(parsed.path if parsed.scheme == "file" else src)
    candidate = raw_path if raw_path.is_absolute() else (base_dir / raw_path)
    resolved = candidate.resolve()
    try:
        resolved.relative_to(base_dir)
    except ValueError as exc:
        raise ValueError("Audio asset path escapes the configured SSML asset base dir.") from exc
    if not resolved.exists():
        raise FileNotFoundError(f"Audio asset was not found: {resolved}")
    if not resolved.is_file():
        raise ValueError(f"Audio asset is not a regular file: {resolved}")
    return resolved


def _load_audio_from_path(path: Path, sample_rate: int) -> AudioBatch:
    if path.suffix.lower() == ".wav":
        source_rate, data = wavfile.read(str(path))
        if np.issubdtype(data.dtype, np.integer):
            max_value = float(np.iinfo(data.dtype).max)
            waveform = torch.from_numpy(data.astype(np.float32) / max_value)
        else:
            waveform = torch.from_numpy(data.astype(np.float32))
        waveform = waveform.transpose(0, 1) if waveform.ndim == 2 else waveform
    else:
        waveform, source_rate = torchaudio.load(str(path))

    waveform = _mono_float_waveform(waveform)
    waveform = _resample_waveform(waveform, source_rate=source_rate, target_rate=sample_rate)
    return AudioBatch(
        waveform=waveform,
        sample_rate=sample_rate,
        metadata={"audio_src": str(path), "audio_src_sample_rate": int(source_rate)},
    )


def _apply_clip(audio: AudioBatch, clip_begin_ms: int | None, clip_end_ms: int | None) -> AudioBatch:
    if clip_begin_ms is None and clip_end_ms is None:
        return audio
    start_sample = max(0, int(round((clip_begin_ms or 0) * audio.sample_rate / 1000.0)))
    end_sample = audio.waveform.size(-1)
    if clip_end_ms is not None:
        end_sample = min(end_sample, int(round(clip_end_ms * audio.sample_rate / 1000.0)))
    clipped = audio.waveform[:, start_sample:max(start_sample, end_sample)]
    metadata = dict(audio.metadata or {})
    metadata["clip_begin_ms"] = clip_begin_ms
    metadata["clip_end_ms"] = clip_end_ms
    return AudioBatch(waveform=clipped, sample_rate=audio.sample_rate, metadata=metadata)


def _load_audio_insert(
    operation: SSMLAudio,
    *,
    sample_rate: int,
    asset_base_dir: str | Path | None,
) -> AudioBatch:
    resolved = _resolve_audio_src(operation.src, asset_base_dir=asset_base_dir)
    audio = _load_audio_from_path(resolved, sample_rate=sample_rate)
    audio = _apply_clip(audio, operation.clip_begin_ms, operation.clip_end_ms)
    audio = _apply_volume(audio, operation.volume_db)
    audio = _apply_fade(audio, operation.fade_in_ms, operation.fade_out_ms)
    audio.metadata.update(
        {
            "ssml_audio_src": str(resolved),
            "ssml_audio_src_raw": operation.src,
            "ssml_audio_insert": True,
            "ssml_audio_mix_mode": operation.mix_mode,
            "ssml_audio_mix_overlap_ms": operation.mix_overlap_ms,
        }
    )
    return audio


def _merge_waveforms(
    current_waveform: torch.Tensor,
    incoming_waveform: torch.Tensor,
    *,
    mix_mode: str = "append",
    mix_overlap_ms: int = 0,
    sample_rate: int,
) -> tuple[torch.Tensor, int]:
    current_length = int(current_waveform.size(-1))
    incoming_length = int(incoming_waveform.size(-1))
    if current_length == 0:
        return incoming_waveform.detach().cpu(), 0
    if incoming_length == 0:
        return current_waveform.detach().cpu(), current_length

    if mix_mode == "overlay":
        overlap_samples = min(
            current_length,
            max(0, int(round((mix_overlap_ms / 1000.0) * sample_rate))),
        )
        start_sample = max(0, current_length - overlap_samples)
        end_sample = start_sample + incoming_length
        output_length = max(current_length, end_sample)
        merged = torch.zeros(1, output_length, dtype=torch.float32)
        merged[:, :current_length] = current_waveform.detach().cpu()
        merged[:, start_sample:end_sample] += incoming_waveform.detach().cpu()
        return merged.clamp(-1.0, 1.0), start_sample

    start_sample = current_length
    merged = torch.cat([current_waveform.detach().cpu(), incoming_waveform.detach().cpu()], dim=-1)
    return merged, start_sample


def render_ssml_document(
    document: SSMLDocument,
    synthesize_segment: Callable[[SSMLSpeechSegment], AudioBatch],
    sample_rate: int = 24000,
    asset_base_dir: str | Path | None = None,
) -> AudioBatch:
    # Use a list to collect segments for O(N) efficiency
    segments: list[torch.Tensor] = []
    marks: list[dict[str, int | str]] = []
    inserted_audio_sources: list[str] = []
    inserted_audio_events: list[dict[str, int | str]] = []
    current_sample_offset = 0
    speech_count = 0
    break_count = 0
    audio_insert_count = 0
    audio_overlay_count = 0

    def _append_to_rendered(incoming: torch.Tensor, mode: str = "append", overlap_ms: int = 0):
        nonlocal current_sample_offset
        if mode == "overlay":
            # Overlay still requires careful handling.
            combined = torch.cat(segments, dim=-1) if segments else torch.zeros(1, 0)
            segments.clear()
            merged, start_sample = _merge_waveforms(
                combined, incoming, mix_mode="overlay", mix_overlap_ms=overlap_ms, sample_rate=sample_rate
            )
            segments.append(merged)
            current_sample_offset = int(merged.size(-1))
            return start_sample
        else:
            segments.append(incoming.detach().cpu())
            start_sample = current_sample_offset
            current_sample_offset += int(incoming.size(-1))
            return start_sample

    for operation in document.operations:
        if isinstance(operation, SSMLMark):
            marks.append(
                {
                    "name": operation.name,
                    "sample_offset": current_sample_offset,
                    "time_ms": int(round((current_sample_offset / max(sample_rate, 1)) * 1000)),
                }
            )
            continue

        if isinstance(operation, SSMLBreak):
            silence = _silence(operation.duration_ms, sample_rate=sample_rate)
            _append_to_rendered(silence.waveform, mode="append")
            break_count += 1
            continue

        if isinstance(operation, SSMLAudio):
            audio = _load_audio_insert(operation, sample_rate=sample_rate, asset_base_dir=asset_base_dir)
            start_sample = _append_to_rendered(
                audio.waveform, mode=operation.mix_mode, overlap_ms=operation.mix_overlap_ms
            )
            resolved_src = audio.metadata.get("ssml_audio_src", operation.src)
            inserted_audio_sources.append(resolved_src)
            inserted_audio_events.append(
                {
                    "source": resolved_src,
                    "start_sample": start_sample,
                    "time_ms": int(round((start_sample / max(sample_rate, 1)) * 1000)),
                    "mix_mode": operation.mix_mode,
                    "mix_overlap_ms": operation.mix_overlap_ms,
                    "fade_in_ms": operation.fade_in_ms,
                    "fade_out_ms": operation.fade_out_ms,
                }
            )
            audio_insert_count += 1
            if operation.mix_mode == "overlay":
                audio_overlay_count += 1
            continue

        if isinstance(operation, SSMLSpeechSegment):
            if not operation.text.strip():
                continue
            audio = synthesize_segment(operation)
            audio = _apply_rate(audio, operation.rate_scale)
            audio = _apply_pitch(audio, operation.pitch_scale)
            audio = _apply_volume(audio, operation.volume_db)
            _append_to_rendered(audio.waveform, mode="append")
            speech_count += 1

    final_waveform = torch.cat(segments, dim=-1) if segments else torch.zeros(1, 0)
    rendered = AudioBatch(waveform=final_waveform, sample_rate=sample_rate, metadata={})
    rendered.metadata.update(
        {
            "input_format": "ssml",
            "ssml_warning_count": len(document.warnings),
            "ssml_warnings": list(document.warnings),
            "ssml_operation_count": len(document.operations),
            "ssml_speech_segment_count": speech_count,
            "ssml_break_count": break_count,
            "ssml_audio_insert_count": audio_insert_count,
            "ssml_audio_overlay_count": audio_overlay_count,
            "ssml_inserted_audio_sources": inserted_audio_sources,
            "ssml_inserted_audio_events": inserted_audio_events,
            "ssml_marks": marks,
        }
    )
    return rendered
