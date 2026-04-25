import unittest

import torch
from omegaconf import OmegaConf

from services.tts.frontends.korean_text_frontend import KoreanTextFrontend
from services.tts.planners.transformer_conformer_planner import TransformerConformerPlanner
from src.data import collate_korean


class TestTTSComponents(unittest.TestCase):
    def setUp(self):
        self.config = OmegaConf.create(
            {
                "n_phonemes": 64,
                "d_model": 32,
                "planner_hidden_size": 32,
                "planner_n_layers": 2,
                "planner_n_heads": 4,
                "planner_dropout": 0.0,
                "planner_max_positions": 128,
                "planner_min_total_frames": 10,
                "planner_max_total_frames": 256,
                "speaker_feature_dim": 1,
            }
        )

    def test_korean_frontend_encodes_tokens(self):
        frontend = KoreanTextFrontend()
        condition = frontend.encode("안녕하세요")
        self.assertEqual(condition.language, "ko")
        self.assertIsNotNone(condition.tokens)
        self.assertGreater(condition.tokens.size(1), 0)

    def test_planner_predicts_total_frames(self):
        planner = TransformerConformerPlanner(self.config, device=torch.device("cpu"))
        frontend = KoreanTextFrontend()
        condition = frontend.encode("테스트 문장입니다.")
        plan = planner.forward(condition)
        self.assertIn("predicted_total_frames", plan.metadata)
        self.assertGreater(plan.metadata["predicted_total_frames"], 0)
        self.assertEqual(plan.durations.size(0), 1)

    def test_collate_korean_returns_lengths(self):
        batch = [
            (torch.LongTensor([1, 2, 3]), torch.ones(4, 5, dtype=torch.long), 3, 5),
            (torch.LongTensor([1, 2]), torch.ones(4, 3, dtype=torch.long), 2, 3),
        ]
        text_padded, audio_padded, text_lengths, audio_lengths = collate_korean(batch)
        self.assertEqual(text_padded.shape, (2, 3))
        self.assertEqual(audio_padded.shape, (2, 4, 5))
        self.assertTrue(torch.equal(text_lengths, torch.LongTensor([3, 2])))
        self.assertTrue(torch.equal(audio_lengths, torch.LongTensor([5, 3])))


if __name__ == "__main__":
    unittest.main()
