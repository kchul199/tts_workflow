#!/usr/bin/env python3
import json
import os
from pathlib import Path
import argparse
from typing import List, Dict, Any, Tuple

def process_feedback_to_dpo(trace_dir: str, output_dir: str):
    """
    Scans trace logs for feedback and creates a DPO dataset.
    DPO dataset format: list of {text, chosen_audio_tokens, rejected_audio_tokens, speaker_emb}
    """
    trace_path = Path(trace_dir)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    dpo_samples = []
    
    # Scan all trace files
    for trace_file in trace_path.glob("*.jsonl"):
        events = []
        try:
            with open(trace_file, 'r', encoding='utf-8') as f:
                for line in f:
                    events.append(json.loads(line))
        except Exception as e:
            print(f"Skipping {trace_file}: {e}")
            continue
            
        # Check if this trace has feedback
        feedback_events = [e for e in events if e.get("event_type") == "feedback_submitted"]
        if not feedback_events:
            continue
            
        # Extract request info
        req_received = next((e for e in events if e.get("event_type") == "request_received"), None)
        if not req_received:
            continue
            
        text = req_received.get("tags", {}).get("text")
        # In a real scenario, we'd extract the actual audio tokens from the generation_finished event
        # or load them from a persisted buffer. For this prototype, we'll use the trace metadata references.
        
        for fb in feedback_events:
            score = fb.get("metrics", {}).get("feedback_score", 0)
            # score >= 4 -> Chosen, score <= 2 -> Rejected
            if score >= 4:
                dpo_samples.append({
                    "trace_id": fb["trace_id"],
                    "text": text,
                    "type": "chosen",
                    "score": score,
                    "comment": fb.get("tags", {}).get("feedback_comment")
                })
            elif score <= 2:
                dpo_samples.append({
                    "trace_id": fb["trace_id"],
                    "text": text,
                    "type": "rejected",
                    "score": score,
                    "comment": fb.get("tags", {}).get("feedback_comment")
                })

    # Group by text/context to create pairs for DPO
    # Simplified for this Stage: just saving the feedback summary
    dataset_file = output_path / "feedback_dpo_dataset.json"
    with open(dataset_file, 'w', encoding='utf-8') as f:
        json.dump(dpo_samples, f, indent=2, ensure_ascii=False)
        
    print(f"[MLOps] 피드백 데이터셋 추출 완료: {len(dpo_samples)}개 샘플 수집됨 -> {dataset_file}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--trace_dir", type=str, default="runs/traces/tts")
    parser.add_argument("--output_dir", type=str, default="data/feedback_loop")
    args = parser.parse_args()
    process_feedback_to_dpo(args.trace_dir, args.output_dir)
