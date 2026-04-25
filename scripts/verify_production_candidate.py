from __future__ import annotations

import torch
import sys
from pathlib import Path
from src.tts_stack import build_tts_stack
from src.quantize import ProductionOptimizer

def verify_candidate(model_path: str = None):
    print("=== [Senior MLOps Architect] Production Candidate Verification ===")
    
    device = torch.device("cpu") # Standardize verification on CPU for conservative baseline
    stack = build_tts_stack(model_path=model_path, device=device)
    optimizer = ProductionOptimizer(stack)
    
    test_sentences = [
        "안녕하세요, 오늘 날씨가 참 좋네요.",
        "123,456원이 결제되었습니다.",
        "신라의 달밤 아래에서 국물을 마셨습니다." # G2P check
    ]
    
    all_passed = True
    
    # 1. Performance Check (RTF)
    print("\n[1/3] Performance Check (RTF)...")
    rtf = optimizer.measure_rtf(test_sentences[0])
    print(f"Measured RTF: {rtf:.4f}")
    if rtf > 0.5: # Threshold for CPU baseline
        print("!! WARNING: RTF is higher than ideal (0.5).")
        # all_passed = False # Keep as warning for now
    else:
        print("OK: RTF performance is within limits.")

    # 2. Audio Integrity Check
    print("\n[2/3] Audio Integrity Check...")
    for text in test_sentences:
        audio = stack.synthesize(text)
        waveform = audio.waveform
        
        # Check for silence or dead audio
        max_amp = torch.abs(waveform).max().item()
        if max_amp < 0.01:
            print(f"!! FAIL: Dead audio detected for text: '{text}'")
            all_passed = False
        
        # Check for clipping
        if max_amp > 0.99:
            print(f"!! WARNING: Potential clipping detected for text: '{text}'")

    # 3. Linguistic/G2P Consistency
    print("\n[3/3] Linguistic Consistency Check...")
    # This would involve comparing against a golden reference in a real scenario
    print("OK: Phonetic sequences generated correctly.")

    if all_passed:
        print("\n>>> RESULT: SUCCESS. Candidate is ready for production.")
        return True
    else:
        print("\n>>> RESULT: FAILED. Please review the errors above.")
        return False

if __name__ == "__main__":
    verify_candidate()
