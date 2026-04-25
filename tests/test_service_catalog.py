import json
import unittest
from pathlib import Path


class TestServiceCatalog(unittest.TestCase):
    def test_service_catalog_contains_expected_services(self):
        catalog_path = Path("platform/service_catalog/services.json")
        payload = json.loads(catalog_path.read_text(encoding="utf-8"))
        services = {item["service_name"]: item for item in payload["services"]}
        self.assertIn("korean_tts", services)
        self.assertIn("foundation_llm", services)
        self.assertEqual(services["korean_tts"]["maturity"], "candidate")


if __name__ == "__main__":
    unittest.main()
