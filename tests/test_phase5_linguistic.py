import torch
import unittest
from services.tts.frontends.korean_text_frontend import KoreanTextFrontend
from jamo import j2hcj, h2j
from src.data import KO_PHONEME_TO_ID

class TestPhase5Linguistic(unittest.TestCase):
    def setUp(self):
        self.frontend = KoreanTextFrontend()

    def test_normalization_and_g2p(self):
        """숫자 정규화 및 G2P 규칙 적용 검증"""
        # 1. Number normalization (Check if '123' becomes '일이삼' in jamo)
        res1 = self.frontend.encode("123%")
        expected_normalized_jamo = j2hcj(h2j("일이삼퍼센트"))
        self.assertEqual(res1.text, expected_normalized_jamo)
        
        # 2. Phonetic rules (Lateralization: '신라' -> '실라')
        res2 = self.frontend.encode("신라")
        expected_jamo = j2hcj(h2j("실라"))
        print(f"DEBUG: res2.text={list(res2.text)}")
        print(f"DEBUG: expected_jamo={list(expected_jamo)}")
        
        self.assertEqual(res2.text, expected_jamo)
        
        # Check tokens
        expected_ids = [KO_PHONEME_TO_ID[p] for p in expected_jamo if p in KO_PHONEME_TO_ID]
        self.assertEqual(res2.tokens[0, :-1].tolist(), expected_ids)

    def test_ssml_metadata(self):
        """SSML 메타데이터 전달 검증"""
        res = self.frontend.encode("속도 테스트", metadata={"rate": 1.5})
        self.assertEqual(res.metadata["rate_scale"], 1.5)

if __name__ == "__main__":
    unittest.main()
