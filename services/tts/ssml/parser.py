from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from services.tts.ssml.ir import SSMLAudio, SSMLBreak, SSMLDocument, SSMLMark, SSMLSpeechSegment


class SSMLParseError(ValueError):
    """Raised when incoming SSML cannot be interpreted safely."""


@dataclass
class _SSMLContext:
    rate_scale: float = 1.0
    volume_db: float = 0.0
    pitch_scale: float = 1.0


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _collapse_whitespace(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def _parse_time_ms(value: str, *, field_name: str) -> int:
    normalized = value.strip().lower()
    if normalized.endswith("ms"):
        return max(0, int(float(normalized[:-2])))
    if normalized.endswith("s"):
        return max(0, int(float(normalized[:-1]) * 1000))
    raise SSMLParseError(f"Unsupported {field_name} value: {value}")


def _get_first_attr(element: ET.Element, *names: str) -> str | None:
    for name in names:
        if name in element.attrib:
            return element.attrib[name]
    return None


def _parse_break_duration_ms(element: ET.Element) -> int:
    time_value = element.attrib.get("time")
    if time_value:
        return _parse_time_ms(time_value, field_name="break time")

    strength = element.attrib.get("strength", "medium").strip().lower()
    return {
        "none": 0,
        "x-weak": 125,
        "weak": 250,
        "medium": 500,
        "strong": 750,
        "x-strong": 1000,
    }.get(strength, 500)


def _parse_rate_scale(value: str | None) -> float:
    if not value:
        return 1.0
    normalized = value.strip().lower()
    presets = {
        "x-slow": 0.5,
        "slow": 0.75,
        "medium": 1.0,
        "default": 1.0,
        "fast": 1.25,
        "x-fast": 1.5,
    }
    if normalized in presets:
        return presets[normalized]
    if normalized.endswith("%"):
        try:
            return max(0.1, float(normalized[:-1]) / 100.0)
        except ValueError:
            return 1.0
    return 1.0


def _parse_pitch_scale(value: str | None) -> float:
    """
    Parses SSML pitch attribute.
    Handles presets (x-low, low, medium, high, x-high) and percentage shifts.
    """
    if not value:
        return 1.0
    normalized = value.strip().lower()
    presets = {
        "x-low": 0.8,
        "low": 0.9,
        "medium": 1.0,
        "default": 1.0,
        "high": 1.1,
        "x-high": 1.2,
    }
    if normalized in presets:
        return presets[normalized]

    if normalized.endswith("%"):
        try:
            # e.g., "+10%" -> 1.1, "-10%" -> 0.9
            shift = float(normalized[:-1]) / 100.0
            return max(0.5, 1.0 + shift)
        except ValueError:
            return 1.0
    return 1.0


def _parse_volume_db(value: str | None) -> float:
    if not value:
        return 0.0
    normalized = value.strip().lower()
    presets = {
        "silent": -60.0,
        "x-soft": -12.0,
        "soft": -6.0,
        "medium": 0.0,
        "default": 0.0,
        "loud": 6.0,
        "x-loud": 12.0,
    }
    if normalized in presets:
        return presets[normalized]
    if normalized.endswith("db"):
        try:
            return float(normalized[:-2])
        except ValueError as exc:  # pragma: no cover
            raise SSMLParseError(f"Unsupported volume value: {value}") from exc
    return 0.0


def _append_text_segment(
    operations: list[SSMLSpeechSegment | SSMLBreak | SSMLMark | SSMLAudio],
    text: str | None,
    context: _SSMLContext,
    metadata: dict | None = None,
    phoneme_override: str | None = None,
) -> None:
    normalized = _collapse_whitespace(text)
    if not normalized:
        return
    operations.append(
        SSMLSpeechSegment(
            text=normalized,
            rate_scale=context.rate_scale,
            volume_db=context.volume_db,
            pitch_scale=context.pitch_scale,
            phoneme_override=_collapse_whitespace(phoneme_override) or None,
            metadata=metadata or {},
        )
    )


def _extract_text(element: ET.Element) -> str:
    return _collapse_whitespace("".join(element.itertext()))


def _normalize_say_as(text: str, interpret_as: str | None) -> str:
    if not interpret_as:
        return text
    normalized_mode = interpret_as.strip().lower()
    if normalized_mode in {"characters", "spell-out"}:
        return " ".join(list(text.replace(" ", "")))
    if normalized_mode in {"digits", "number"}:
        return " ".join(ch for ch in text if ch.isdigit()) or text
    return text


def _walk_children(
    parent: ET.Element,
    context: _SSMLContext,
    operations: list[SSMLSpeechSegment | SSMLBreak | SSMLMark | SSMLAudio],
    warnings: list[str],
    allow_unsupported: bool,
) -> None:
    _append_text_segment(operations, parent.text, context)
    for child in parent:
        _handle_element(child, context, operations, warnings, allow_unsupported)
        _append_text_segment(operations, child.tail, context)


def _handle_element(
    element: ET.Element,
    context: _SSMLContext,
    operations: list[SSMLSpeechSegment | SSMLBreak | SSMLMark | SSMLAudio],
    warnings: list[str],
    allow_unsupported: bool,
) -> None:
    tag = _local_name(element.tag)

    if tag in {"speak", "p", "s", "voice", "lang"}:
        _walk_children(element, context, operations, warnings, allow_unsupported)
        return

    if tag == "break":
        operations.append(SSMLBreak(duration_ms=_parse_break_duration_ms(element)))
        return

    if tag == "mark":
        mark_name = element.attrib.get("name")
        if not mark_name:
            raise SSMLParseError("<mark> requires a name attribute.")
        operations.append(SSMLMark(name=mark_name))
        return

    if tag == "sub":
        alias = element.attrib.get("alias")
        if alias:
            _append_text_segment(operations, alias, context, metadata={"source_tag": "sub"})
        else:
            _walk_children(element, context, operations, warnings, allow_unsupported)
        return

    if tag == "say-as":
        raw = _extract_text(element)
        normalized = _normalize_say_as(raw, element.attrib.get("interpret-as"))
        _append_text_segment(
            operations,
            normalized,
            context,
            metadata={"source_tag": "say-as", "interpret_as": element.attrib.get("interpret-as")},
        )
        return

    if tag == "phoneme":
        phoneme_value = element.attrib.get("ph")
        if not phoneme_value:
            raise SSMLParseError("<phoneme> requires a ph attribute.")
        fallback_text = _extract_text(element) or _collapse_whitespace(phoneme_value)
        _append_text_segment(
            operations,
            fallback_text,
            context,
            metadata={
                "source_tag": "phoneme",
                "surface_text": fallback_text,
                "alphabet": element.attrib.get("alphabet"),
            },
            phoneme_override=phoneme_value,
        )
        return

    if tag == "prosody":
        scoped_context = _SSMLContext(
            rate_scale=_parse_rate_scale(element.attrib.get("rate")) * context.rate_scale,
            volume_db=context.volume_db + _parse_volume_db(element.attrib.get("volume")),
            pitch_scale=_parse_pitch_scale(element.attrib.get("pitch")) * context.pitch_scale,
        )
        _walk_children(element, scoped_context, operations, warnings, allow_unsupported)
        return

    if tag == "audio":
        src = _collapse_whitespace(element.attrib.get("src"))
        fallback_text = _extract_text(element)
        if not src:
            if fallback_text:
                _append_text_segment(
                    operations,
                    fallback_text,
                    context,
                    metadata={"source_tag": "audio_fallback"},
                )
                return
            raise SSMLParseError("<audio> requires a src attribute or fallback text.")

        clip_begin = element.attrib.get("clipBegin")
        clip_end = element.attrib.get("clipEnd")
        fade_in = _get_first_attr(element, "fadeIn", "fade-in", "data-fade-in")
        fade_out = _get_first_attr(element, "fadeOut", "fade-out", "data-fade-out")
        mix_mode = _collapse_whitespace(_get_first_attr(element, "mix", "data-mix")) or "append"
        mix_mode = mix_mode.lower()
        if mix_mode not in {"append", "overlay"}:
            raise SSMLParseError("audio mix must be one of: append, overlay.")
        mix_overlap = _get_first_attr(
            element,
            "mixOverlap",
            "mix-overlap",
            "data-mix-overlap",
        )
        clip_begin_ms = _parse_time_ms(clip_begin, field_name="audio clipBegin") if clip_begin else None
        clip_end_ms = _parse_time_ms(clip_end, field_name="audio clipEnd") if clip_end else None
        fade_in_ms = _parse_time_ms(fade_in, field_name="audio fadeIn") if fade_in else 0
        fade_out_ms = _parse_time_ms(fade_out, field_name="audio fadeOut") if fade_out else 0
        mix_overlap_ms = _parse_time_ms(mix_overlap, field_name="audio mixOverlap") if mix_overlap else 0
        if clip_begin_ms is not None and clip_end_ms is not None and clip_end_ms < clip_begin_ms:
            raise SSMLParseError("audio clipEnd must be greater than or equal to clipBegin.")

        operations.append(
            SSMLAudio(
                src=src,
                clip_begin_ms=clip_begin_ms,
                clip_end_ms=clip_end_ms,
                volume_db=context.volume_db + _parse_volume_db(element.attrib.get("soundLevel")),
                fade_in_ms=fade_in_ms,
                fade_out_ms=fade_out_ms,
                mix_mode=mix_mode,
                mix_overlap_ms=mix_overlap_ms,
                metadata={
                    "source_tag": "audio",
                    "fallback_text": fallback_text,
                    "fetch_hint": element.attrib.get("fetchtimeout"),
                },
            )
        )
        return

    if allow_unsupported:
        warnings.append(f"Unsupported SSML tag ignored: <{tag}>")
        _walk_children(element, context, operations, warnings, allow_unsupported)
        return

    raise SSMLParseError(f"Unsupported SSML tag: <{tag}>")


def parse_ssml_document(ssml: str, allow_unsupported: bool = False) -> SSMLDocument:
    normalized = ssml.strip()
    if not normalized:
        raise SSMLParseError("SSML payload is empty.")

    if "<" not in normalized:
        return SSMLDocument(
            operations=[SSMLSpeechSegment(text=_collapse_whitespace(normalized))],
            metadata={"root_tag": None, "input_format": "ssml"},
        )

    try:
        root = ET.fromstring(normalized)
    except ET.ParseError as exc:
        raise SSMLParseError(f"Invalid SSML payload: {exc}") from exc

    if _local_name(root.tag) != "speak":
        raise SSMLParseError("SSML root element must be <speak>.")

    operations: list[SSMLSpeechSegment | SSMLBreak | SSMLMark | SSMLAudio] = []
    warnings: list[str] = []
    _walk_children(root, _SSMLContext(), operations, warnings, allow_unsupported)
    if not operations:
        raise SSMLParseError("SSML document does not contain any synthesizeable content.")

    return SSMLDocument(
        operations=operations,
        warnings=warnings,
        metadata={
            "root_tag": "speak",
            "input_format": "ssml",
            "operation_count": len(operations),
        },
    )
