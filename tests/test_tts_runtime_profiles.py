import unittest

from src.tts_stack import load_runtime_profile


class TestTTSRuntimeProfiles(unittest.TestCase):
    def test_base_profile_loads(self):
        profile = load_runtime_profile("base")
        self.assertEqual(profile.name, "base")
        self.assertFalse(profile.streaming)
        self.assertGreater(profile.sampler_steps, 0)

    def test_streaming_profile_loads(self):
        profile = load_runtime_profile("streaming")
        self.assertEqual(profile.name, "streaming")
        self.assertTrue(profile.streaming)
        self.assertIsNotNone(profile.chunk_seconds)


if __name__ == "__main__":
    unittest.main()
