from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

import torch
from tqdm import tqdm

from src.data import parse_kss_transcript
from src.infer import KoreanTTSInfer


def _load_asr_dependencies() -> tuple[Any, Any]:
    try:
        import jiwer
        import whisper
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(
            "Semantic validation dependencies are unavailable. Install openai-whisper and jiwer."
        ) from exc
    return whisper, jiwer


class ProductionValidator:
    """Validate semantic fidelity with Whisper-based CER/WER checks."""

    def __init__(self, device: str = "cpu"):
        whisper, jiwer = _load_asr_dependencies()
        print("[Architect's Report] 품질 검증용 Whisper 모델 로딩 중...")
        self.asr_model = whisper.load_model("base", device=device)
        self.jiwer = jiwer
        self.device = device

    def calculate_metrics(self, reference_text: str, audio_path: str) -> tuple[float, float, str]:
        result = self.asr_model.transcribe(audio_path, language="ko")
        hypothesis = result["text"].strip()
        cer = float(self.jiwer.cer(reference_text, hypothesis))
        wer = float(self.jiwer.wer(reference_text, hypothesis))
        return cer, wer, hypothesis

    def validate_checkpoint(
        self,
        model_path: str,
        test_samples: int = 10,
        cer_threshold: float = 0.15,
    ) -> dict:
        infer = KoreanTTSInfer(model_path=model_path, device=self.device)
        transcript_dict = parse_kss_transcript("data/transcript.v.1.4.txt")
        test_ids = list(transcript_dict.keys())[:test_samples]

        total_cer = 0.0
        total_wer = 0.0
        samples_checked = 0
        samples = []

        for fid in tqdm(test_ids, desc="Semantic Validation"):
            text = transcript_dict[fid]
            audio_path = f"val_tmp_{fid}.wav"

            try:
                infer.generate(text, output_path=audio_path)
                cer, wer, recognized = self.calculate_metrics(text, audio_path)

                print(f"\n[Ref]: {text}")
                print(f"[Hyp]: {recognized} (CER: {cer:.4f}, WER: {wer:.4f})")

                total_cer += cer
                total_wer += wer
                samples_checked += 1
                samples.append(
                    {
                        "id": fid,
                        "reference": text,
                        "hypothesis": recognized,
                        "cer": cer,
                        "wer": wer,
                    }
                )
            except Exception as exc:  # noqa: BLE001
                print(f"[Error] {fid} 검증 실패: {exc}")
            finally:
                if os.path.exists(audio_path):
                    os.remove(audio_path)

        avg_cer = (total_cer / samples_checked) if samples_checked > 0 else None
        avg_wer = (total_wer / samples_checked) if samples_checked > 0 else None
        is_passed = avg_cer is not None and avg_cer < cer_threshold
        return {
            "status": "passed" if is_passed else "failed",
            "metric_name": "cer",
            "avg_cer": avg_cer,
            "avg_wer": avg_wer,
            "threshold": cer_threshold,
            "sample_count": samples_checked,
            "samples": samples,
            "model_path": str(model_path),
        }


def validate_model_semantics(
    model_path: str,
    test_samples: int = 10,
    cer_threshold: float = 0.15,
    device: str | None = None,
) -> dict:
    resolved_device = device or ("mps" if torch.backends.mps.is_available() else "cpu")
    try:
        validator = ProductionValidator(device=resolved_device)
    except RuntimeError as exc:
        return {
            "status": "unavailable",
            "metric_name": "cer",
            "avg_cer": None,
            "avg_wer": None,
            "threshold": cer_threshold,
            "sample_count": 0,
            "samples": [],
            "error": str(exc),
            "model_path": str(model_path),
        }
    return validator.validate_checkpoint(
        model_path=model_path,
        test_samples=test_samples,
        cer_threshold=cer_threshold,
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model_path", type=str, required=True)
    parser.add_argument("--test_samples", type=int, default=10)
    parser.add_argument("--cer_threshold", type=float, default=0.15)
    parser.add_argument("--output-json", type=str)
    args = parser.parse_args()

    report = validate_model_semantics(
        model_path=args.model_path,
        test_samples=args.test_samples,
        cer_threshold=args.cer_threshold,
    )
    if args.output_json:
        output_path = Path(args.output_json)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    if report["status"] == "passed":
        print(f"\n[Architect's Approval] PASS: 평균 CER {report['avg_cer']:.4f} (기준 충족)")
        return 0
    if report["status"] == "unavailable":
        print(f"\n[Architect's Report] SKIP: {report['error']}")
        return 2
    avg_cer = report["avg_cer"]
    avg_cer_text = f"{avg_cer:.4f}" if avg_cer is not None else "N/A"
    print(f"\n[Architect's Rejection] FAIL: 평균 CER {avg_cer_text} (기준 미달)")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
