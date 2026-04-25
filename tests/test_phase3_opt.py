import torch
import unittest
import os
from src.tts_stack import build_tts_stack
from src.quantize import ModelQuantizer
from scripts.export_onnx import export_planner_onnx, export_generator_onnx

class TestPhase3Optimization(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.device = torch.device("cpu")
        cls.stack = build_tts_stack(device=cls.device)

    def test_quantization(self):
        """양자화 수행 및 저장 검증"""
        quantizer = ModelQuantizer(self.stack)
        output_path = "checkpoints/test_quantized.pth"
        quantizer.save_quantized_stack(output_path, mode="fp16")
        self.assertTrue(os.path.exists(output_path))
        
        # Load and check
        data = torch.load(output_path)
        self.assertEqual(data["quantization_mode"], "fp16")

    def test_onnx_export(self):
        """ONNX 익스포트 검증"""
        planner_onnx = "checkpoints/test_planner.onnx"
        generator_onnx = "checkpoints/test_generator.onnx"
        
        export_planner_onnx(self.stack.planner, planner_onnx)
        export_generator_onnx(self.stack.generator, generator_onnx)
        
        self.assertTrue(os.path.exists(planner_onnx))
        self.assertTrue(os.path.exists(generator_onnx))

if __name__ == "__main__":
    unittest.main()
