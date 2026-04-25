import unittest

import torch
from omegaconf import OmegaConf

from services.tts.generators.flow_matching_dit import FlowMatchingDiTGenerator
from services.tts.types import SemanticPlan


class TestFlowMatchingGenerator(unittest.TestCase):
    def setUp(self):
        self.config = OmegaConf.create(
            {
                "n_phonemes": 64,
                "n_audio_tokens": 32,
                "n_codebooks": 4,
                "d_model": 32,
                "sample_rate": 24000,
                "frame_rate": 50.0,
                "flow_hidden_size": 32,
                "flow_n_layers": 2,
                "flow_n_heads": 4,
                "flow_steps": 4,
                "flow_aux_ce_weight": 0.2,
                "flow_max_positions": 128,
                "duration_ratio": 4.0,
                "speaker_feature_dim": 1,
                "dropout": 0.0,
            }
        )

    def test_forward_training_returns_loss_terms(self):
        generator = FlowMatchingDiTGenerator(self.config, device=torch.device("cpu"))
        text_tokens = torch.randint(0, self.config.n_phonemes, (2, 10))
        audio_tokens = torch.randint(0, self.config.n_audio_tokens, (2, self.config.n_codebooks, 18))

        training_output = generator.forward_training(text_tokens, audio_tokens)

        self.assertIn("loss", training_output)
        self.assertIn("loss_terms", training_output)
        self.assertGreater(training_output["loss"].item(), 0.0)
        self.assertIn("flow_matching_loss", training_output["loss_terms"])

    def test_forward_generates_representation_tokens(self):
        generator = FlowMatchingDiTGenerator(self.config, device=torch.device("cpu"))
        plan = SemanticPlan(
            content=torch.randint(0, self.config.n_phonemes, (1, 8)),
            metadata={"max_len": 16, "sampler_steps": 3},
        )

        representation = generator.forward(plan)

        self.assertEqual(representation.values.shape[0], 1)
        self.assertEqual(representation.values.shape[1], self.config.n_codebooks)
        self.assertLessEqual(representation.values.shape[-1], 16)
        self.assertEqual(representation.tokenizer_version, "tok_v2_flow_matching")


if __name__ == "__main__":
    unittest.main()
