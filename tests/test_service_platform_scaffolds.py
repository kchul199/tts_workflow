import unittest

from services.callbot import CallbotRuntimeService
from services.kms import KMSRuntimeService
from services.llm import LLMRuntimeService
from services.stt import STTRuntimeService


class TestServicePlatformScaffolds(unittest.TestCase):
    def test_stt_scaffold_descriptor(self):
        service = STTRuntimeService()
        self.assertEqual(service.descriptor.domain, "stt")
        self.assertEqual(service.health()["status"], "healthy")

    def test_llm_scaffold_descriptor(self):
        service = LLMRuntimeService()
        self.assertEqual(service.descriptor.domain, "llm")
        self.assertIn("tool_calling", service.descriptor.runtime_profiles)

    def test_callbot_scaffold_descriptor(self):
        service = CallbotRuntimeService()
        self.assertEqual(service.descriptor.domain, "callbot")

    def test_kms_scaffold_descriptor(self):
        service = KMSRuntimeService()
        self.assertEqual(service.descriptor.domain, "kms")


if __name__ == "__main__":
    unittest.main()
