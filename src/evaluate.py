from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import librosa
import numpy as np
import torch
import torch.nn.functional as F
from tqdm import tqdm
from transformers import Wav2Vec2FeatureExtractor, WavLMModel

from src.data import parse_kss_transcript
from src.infer import KoreanTTSInfer


class SpeakerSimilarityValidator:
    """WavLM 기반 화자 유사도 측정기"""

    def __init__(self, device: str = "cpu"):
        self.device = torch.device(device)
        self.feature_extractor = Wav2Vec2FeatureExtractor.from_pretrained("microsoft/wavlm-base-plus")
        self.model = WavLMModel.from_pretrained("microsoft/wavlm-base-plus").to(self.device)
        self.model.eval()

    @torch.no_grad()
    def get_embedding(self, wav_path: str) -> torch.Tensor:
        # torchaudio.load can have backend issues, using librosa for better compatibility
        wav, sr = librosa.load(wav_path, sr=16000)
        wav = torch.from_numpy(wav).unsqueeze(0)
        
        inputs = self.feature_extractor(wav.squeeze(0), return_tensors="pt", sampling_rate=16000).to(self.device)
        outputs = self.model(**inputs)
        # Mean pooling over time to get speaker-like embedding
        embeddings = outputs.last_hidden_state.mean(dim=1)
        return F.normalize(embeddings, p=2, dim=1)

    def calculate_similarity(self, wav_path1: str, wav_path2: str) -> float:
        emb1 = self.get_embedding(wav_path1)
        emb2 = self.get_embedding(wav_path2)
        sim = F.cosine_similarity(emb1, emb2)
        return float(sim.item())


def calculate_mcd(target_wav: str, gen_wav: str) -> float:
    """Calculate a lightweight MFCC-distance proxy for acoustic quality."""
    try:
        y_target, sr = librosa.load(target_wav, sr=24000)
        y_gen, _ = librosa.load(gen_wav, sr=24000)

        min_len = min(len(y_target), len(y_gen))
        y_target, y_gen = y_target[:min_len], y_gen[:min_len]

        mfcc_target = librosa.feature.mfcc(y=y_target, sr=sr, n_mfcc=13)
        mfcc_gen = librosa.feature.mfcc(y=y_gen, sr=sr, n_mfcc=13)

        return float(np.sqrt(np.mean((mfcc_target - mfcc_gen) ** 2)))
    except Exception as exc:  # noqa: BLE001
        print(f"[Error] 품질 측정 실패: {exc}")
        return float("inf")


def evaluate_model(
    model_path: str,
    test_samples: int = 5,
    mcd_threshold: float = 15.0,
    sim_threshold: float = 0.8,
) -> dict:
    """Run the acoustic gate (MCD + Speaker Similarity) and return a report."""
    device = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
    print(f"[Architect's Report] 모델 품질 평가 시작 (Device: {device}): {model_path}")
    
    infer = KoreanTTSInfer(model_path=model_path, device=device)
    sim_validator = SpeakerSimilarityValidator(device=device)
    
    transcript_dict = parse_kss_transcript("data/transcript.v.1.4.txt")
    test_ids = list(transcript_dict.keys())[:test_samples]

    mcd_scores: list[float] = []
    sim_scores: list[float] = []
    evaluated_ids: list[str] = []
    skipped_ids: list[str] = []

    for fid in tqdm(test_ids, desc="Evaluating"):
        original_wav = f"data/wavs/{fid}.wav"
        if not os.path.exists(original_wav):
            skipped_ids.append(fid)
            continue

        gen_wav = f"eval_{fid}.wav"
        text = transcript_dict[fid]
        try:
            infer.generate(text, output_path=gen_wav)
            
            # 1. Acoustic Quality (MCD-like)
            mcd = calculate_mcd(original_wav, gen_wav)
            mcd_scores.append(mcd)
            
            # 2. Speaker Similarity (WavLM)
            sim = sim_validator.calculate_similarity(original_wav, gen_wav)
            sim_scores.append(sim)
            
            evaluated_ids.append(fid)
        finally:
            if os.path.exists(gen_wav):
                os.remove(gen_wav)

    avg_mcd = float(np.mean(mcd_scores)) if mcd_scores else None
    avg_sim = float(np.mean(sim_scores)) if sim_scores else None
    
    mcd_passed = avg_mcd is not None and avg_mcd < mcd_threshold
    sim_passed = avg_sim is not None and avg_sim > sim_threshold
    
    is_passed = mcd_passed and sim_passed
    
    report = {
        "status": "passed" if is_passed else "failed",
        "metrics": {
            "avg_mcd_like": avg_mcd,
            "avg_speaker_similarity": avg_sim,
        },
        "thresholds": {
            "mcd_threshold": mcd_threshold,
            "sim_threshold": sim_threshold,
        },
        "sample_count": len(mcd_scores),
        "evaluated_ids": evaluated_ids,
        "skipped_ids": skipped_ids,
        "model_path": str(model_path),
    }
    
    if avg_mcd is None:
        print("[Architect's Report] 평가 가능한 샘플이 없어 품질 게이트를 통과하지 못했습니다.")
    else:
        print(f"[Architect's Report] 최종 평균 MCD-like: {avg_mcd:.4f} (Threshold: {mcd_threshold})")
        print(f"[Architect's Report] 최종 평균 Speaker Similarity: {avg_sim:.4f} (Threshold: {sim_threshold})")
    
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model_path", type=str, required=True)
    parser.add_argument("--test_samples", type=int, default=5)
    parser.add_argument("--mcd_threshold", type=float, default=15.0)
    parser.add_argument("--sim_threshold", type=float, default=0.8)
    parser.add_argument("--output-json", type=str)
    args = parser.parse_args()

    report = evaluate_model(
        model_path=args.model_path,
        test_samples=args.test_samples,
        mcd_threshold=args.mcd_threshold,
        sim_threshold=args.sim_threshold,
    )
    if args.output_json:
        output_path = Path(args.output_json)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    if report["status"] == "passed":
        print("PASS: 모델 품질이 모든 기준을 충족합니다.")
        return 0

    print("FAIL: 모델 품질이 기준에 미달합니다.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
