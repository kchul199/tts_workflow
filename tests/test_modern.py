import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import torch
from omegaconf import OmegaConf

from services.tts.checkpoints import build_checkpoint_stem, save_training_checkpoint
from services.tts.generators.flow_matching_dit import FlowMatchingDiTGenerator
from services.tts.planners.transformer_conformer_planner import TransformerConformerPlanner


class TestModernTTSArtifacts(unittest.TestCase):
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
                "planner_hidden_size": 32,
                "planner_n_layers": 2,
                "planner_n_heads": 4,
                "planner_dropout": 0.0,
                "planner_max_positions": 128,
                "planner_min_total_frames": 10,
                "planner_max_total_frames": 256,
            }
        )

    def test_checkpoint_stem_uses_flow_matching_naming(self):
        stem = build_checkpoint_stem("v1.0.0", epoch=3)
        self.assertEqual(stem, "flow_matching_tts_v1_0_0_epoch_0003")

    def test_training_checkpoint_saves_component_bundle(self):
        planner = TransformerConformerPlanner(self.config, device=torch.device("cpu"))
        generator = FlowMatchingDiTGenerator(self.config, device=torch.device("cpu"))
        with TemporaryDirectory() as tmpdir:
            result = save_training_checkpoint(
                components={"planner": planner, "generator": generator},
                output_dir=tmpdir,
                epoch=1,
                architecture_version="v1.0.0",
                metrics={"train_loss": 1.23},
            )
            self.assertTrue(Path(result["checkpoint_path"]).exists())
            self.assertTrue(Path(result["metadata_path"]).exists())
            self.assertTrue(Path(result["latest_candidate_path"]).exists())
            self.assertEqual(result["model_version"], "flow_matching_tts_v1_0_0_epoch_0001")


if __name__ == "__main__":
    unittest.main()
