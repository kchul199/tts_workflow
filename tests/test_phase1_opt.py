import torch
import unittest
from services.tts.samplers.offline_sampler import OfflineReducedStepSampler
from src.tts_stack import build_tts_stack
from services.tts.types import RuntimeProfileConfig, SemanticPlan

class TestPhase1Optimization(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.device = torch.device("cpu")
        cls.stack = build_tts_stack(device=cls.device)
        cls.text = "안녕하세요, 최적화 테스트 중입니다."

    def test_solvers_manually(self):
        """Sampler의 Solver 로직 직접 검증"""
        sampler = OfflineReducedStepSampler()
        generator = self.stack.generator
        text_cond = self.stack.frontend.encode(self.text)
        plan = self.stack.planner.forward(text_cond)
        
        # Profile config with dummy values for required fields
        profile = RuntimeProfileConfig(
            name="test",
            sampler_name="heun",
            sampler_steps=2,
            streaming=False,
            target_p95_latency_ms=100.0,
            max_context_seconds=10.0
        )
        
        # Test Heun
        plan.metadata["solver"] = "heun"
        plan.metadata["sampler_steps"] = 2
        audio_heun = sampler.generate(generator, plan, profile)
        self.assertEqual(audio_heun.metadata["solver_used"], "heun")
        
        # Test Midpoint
        plan.metadata["solver"] = "midpoint"
        audio_mid = sampler.generate(generator, plan, profile)
        self.assertEqual(audio_mid.metadata["solver_used"], "midpoint")

    def test_planner_cache(self):
        """Planner 캐시 유효성 검증"""
        planner = self.stack.planner
        planner.clear_cache()
        
        text_cond = self.stack.frontend.encode(self.text)
        # First call
        plan1 = planner.forward(text_cond)
        cache_key = (text_cond.tokens.cpu().numpy().tobytes(), "none")
        self.assertIn(cache_key, planner._cache)
        
        # Second call
        plan2 = planner.forward(text_cond)
        self.assertTrue(torch.equal(plan1.durations, plan2.durations))

if __name__ == "__main__":
    unittest.main()
