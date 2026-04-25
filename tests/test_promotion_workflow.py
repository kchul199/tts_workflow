import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.promote_tts_release import update_environment_manifest


class TestPromotionWorkflow(unittest.TestCase):
    def test_environment_manifest_tracks_previous_release(self):
        with TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            env_dir = root / "platform" / "runtime" / "environments"
            env_dir.mkdir(parents=True, exist_ok=True)
            manifest_path = env_dir / "tts_staging.json"
            manifest_path.write_text(
                json.dumps(
                    {
                        "environment": "staging",
                        "service_name": "korean_tts",
                        "domain": "tts",
                        "updated_at": "2026-04-23T00:00:00+00:00",
                        "active_release": {
                            "model_version": "old",
                            "architecture_version": "v1.0.0",
                            "checkpoint_path": "old.pth",
                            "snapshot_path": "old.json",
                        },
                        "history": [],
                    }
                ),
                encoding="utf-8",
            )

            import scripts.promote_tts_release as promote_module

            original_root = promote_module.ROOT
            original_validate_json = promote_module.validate_json
            try:
                promote_module.ROOT = root
                promote_module.validate_json = lambda path, schema_name: json.loads(path.read_text(encoding="utf-8"))
                updated_manifest = update_environment_manifest(
                    environment="staging",
                    record={
                        "service_name": "korean_tts",
                        "domain": "tts",
                        "created_at": "2026-04-23T01:00:00+00:00",
                        "model_version": "new",
                        "architecture_version": "v1.1.0",
                        "checkpoint_path": "new.pth",
                    },
                    snapshot_path="new.json",
                )
            finally:
                promote_module.ROOT = original_root
                promote_module.validate_json = original_validate_json

            payload = json.loads(updated_manifest.read_text(encoding="utf-8"))
            self.assertEqual(payload["active_release"]["model_version"], "new")
            self.assertEqual(len(payload["history"]), 1)
            self.assertEqual(payload["history"][0]["model_version"], "old")


if __name__ == "__main__":
    unittest.main()
