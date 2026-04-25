import torch
import unittest
from services.tts.recipes.consistency_distillation import ConsistencyDistillationRecipe
from services.tts.trainers.recipe_trainer import RecipeBasedTrainer
from src.tts_stack import build_tts_stack
from omegaconf import OmegaConf

class TestPhase2Optimization(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.device = torch.device("cpu")
        cls.config = OmegaConf.create({
            "model": {
                "n_phonemes": 128,
                "n_audio_tokens": 1024,
                "n_codebooks": 8,
                "d_model": 64, # Small for testing
                "flow_hidden_size": 64,
                "flow_n_layers": 2,
                "planner_n_layers": 2,
            },
            "train": {
                "batch_size": 2,
                "accumulation_steps": 1,
                "distill_lr": 1e-4,
                "ema_decay": 0.9,
            }
        })
        cls.stack = build_tts_stack(device=cls.device, config=cls.config)

    def test_consistency_recipe_loss(self):
        """Consistency Distillation 로스 계산 검증"""
        recipe = ConsistencyDistillationRecipe(self.config, device=self.device)
        components = recipe.build_components()
        
        # Dummy batch: (phonemes, audio_tokens, text_lens, audio_lens)
        p = torch.randint(0, 100, (2, 10))
        a = torch.randint(0, 1024, (2, 8, 20))
        batch = (p, a, None, None)
        
        output = recipe.compute_loss(components, batch)
        self.assertIn("loss", output)
        self.assertIn("consistency_loss", output["loss_terms"])
        self.assertGreater(output["loss"].item(), 0)

    def test_streaming_crossfade(self):
        """스트리밍 크로스페이드 동작 검증"""
        text = "테스트 문장입니다."
        # Generate stream
        stream = self.stack.stream_synthesize(text, max_len=100)
        chunks = list(stream)
        
        self.assertGreater(len(chunks), 0)
        for chunk in chunks:
            self.assertIsNotNone(chunk.waveform)
            self.assertEqual(chunk.waveform.dim(), 2)

if __name__ == "__main__":
    unittest.main()
