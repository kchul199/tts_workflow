from __future__ import annotations

import torch
import torch.nn as nn
from pathlib import Path
from typing import Optional, Any
from src.tts_stack import build_tts_stack

def export_planner_onnx(planner: nn.Module, output_path: str):
    print(f"[Architect] Exporting Planner to ONNX: {output_path}")
    dummy_input = torch.randint(0, 100, (1, 50)) # [Batch, SeqLen]
    
    # We need to wrap or modify forward for ONNX if it returns custom types
    # For now, export the core _encode method or a wrapper
    class PlannerWrapper(nn.Module):
        def __init__(self, inner):
            super().__init__()
            self.inner = inner
        def forward(self, tokens):
            return self.inner._encode(tokens, use_cache=False)

    wrapper = PlannerWrapper(planner).cpu().eval()
    torch.onnx.export(
        wrapper,
        (dummy_input,),
        output_path,
        input_names=["tokens"],
        output_names=["hidden", "durations", "total_frames"],
        dynamic_axes={
            "tokens": {0: "batch_size", 1: "seq_len"},
            "hidden": {0: "batch_size", 1: "seq_len"},
            "durations": {0: "batch_size", 1: "seq_len"},
        },
        opset_version=14
    )

def export_generator_onnx(generator: nn.Module, output_path: str):
    print(f"[Architect] Exporting Generator to ONNX: {output_path}")
    hidden_size = generator.flow_model.hidden_size
    dummy_latent = torch.randn(1, 100, hidden_size)
    dummy_text = torch.randint(0, 100, (1, 10))
    dummy_t = torch.tensor([[[0.5]]])
    
    class GeneratorWrapper(nn.Module):
        def __init__(self, inner):
            super().__init__()
            self.inner = inner
        def forward(self, text, latent, t):
            return self.inner.flow_model.forward_velocity(text, latent, t)

    wrapper = GeneratorWrapper(generator).cpu().eval()
    torch.onnx.export(
        wrapper,
        (dummy_text, dummy_latent, dummy_t),
        output_path,
        input_names=["text", "latent", "t"],
        output_names=["velocity"],
        dynamic_axes={
            "text": {0: "batch_size", 1: "text_len"},
            "latent": {0: "batch_size", 1: "frame_len"},
            "velocity": {0: "batch_size", 1: "frame_len"},
        },
        opset_version=14
    )

if __name__ == "__main__":
    stack = build_tts_stack(device="cpu")
    export_planner_onnx(stack.planner, "checkpoints/planner.onnx")
    export_generator_onnx(stack.generator, "checkpoints/generator.onnx")
