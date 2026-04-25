from __future__ import annotations

import re
from typing import Dict
from jamo import h2j, j2hcj

class KoreanNormalizer:
    def normalize_numbers(self, text: str) -> str:
        mapping = {"1": "일", "2": "이", "3": "삼", "4": "사", "5": "오", "6": "육", "7": "칠", "8": "팔", "9": "구", "0": "영"}
        for digit, word in mapping.items():
            text = text.replace(digit, word)
        return text

    def normalize_symbols(self, text: str) -> str:
        symbols = {"%": "퍼센트", "$": "달러", "&": "앤드", "+": "플러스", "=": "이퀄"}
        for symbol, word in symbols.items():
            text = text.replace(symbol, word)
        return text

    def __call__(self, text: str) -> str:
        text = self.normalize_numbers(text)
        text = self.normalize_symbols(text)
        return text

class RuleBasedKoG2P:
    def __init__(self):
        # Apply rules on Compatibility Jamo (j2hcj output)
        self.jamo_rules = [
            (re.compile(r'ㄴㄹ'), 'ㄹㄹ'), # 신라 -> 실라
            (re.compile(r'ㄹㄴ'), 'ㄹㄹ'), # 칼날 -> 칼랄
            (re.compile(r'ㄱㄴ'), 'ㅇㄴ'), # 국물 -> 궁물
            (re.compile(r'ㅂㄴ'), 'ㅁㄴ'), # 밥물 -> 밤물
        ]

    def apply(self, text: str) -> str:
        # 1. Decompose and convert to compatibility jamo
        jamo_text = j2hcj(h2j(text))
        
        # 2. Apply rules on compatibility jamo sequence
        for pattern, replacement in self.jamo_rules:
            jamo_text = pattern.sub(replacement, jamo_text)
            
        return jamo_text

def preprocess_korean_text_to_jamo(text: str) -> str:
    normalizer = KoreanNormalizer()
    g2p = RuleBasedKoG2P()
    
    normalized = normalizer(text)
    return g2p.apply(normalized)
