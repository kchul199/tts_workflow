import torch
from torch.utils.data import Dataset
import numpy as np
from jamo import h2j, j2hcj
import os

def parse_kss_transcript(file_path):
    """
    [Senior Architect's Utility] KSS 전용 대본 파서.
    KSS 데이터셋의 메타데이터를 읽어 {file_id: expanded_text} 딕셔너리를 생성합니다.
    """
    transcript_dict = {}
    if not os.path.exists(file_path):
        print(f"[Architect's Warning] 대본 파일을 찾을 수 없습니다: {file_path}")
        return transcript_dict

    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            # KSS 형식: path|original|expanded|duration|...
            parts = line.strip().split('|')
            if len(parts) >= 3:
                # '1/1_0000.wav' -> '1_0000' (순수 파일 식별자 추출)
                file_id = os.path.basename(parts[0]).replace('.wav', '')
                # expanded_text (발음대로 적힌 텍스트) 사용으로 학습 안정성 확보
                text = parts[2] 
                transcript_dict[file_id] = text
                
    print(f"[Architect's Report] 총 {len(transcript_dict)}개의 한국어 대본 로드 완료.")
    return transcript_dict

# [Architect's Note] 한국어 특화 자소 기반 음소 사전
# 초성, 중성, 종성을 분리하여 모델이 한국어의 구조적 특징을 학습하게 합니다.
_KO_PHONEMES = [
    'PAD', 'EOS', ' ', '!', '.', '?', ',', '~',
    # 초성/종성 자음
    'ㄱ', 'ㄴ', 'ㄷ', 'ㄹ', 'ㅁ', 'ㅂ', 'ㅅ', 'ㅇ', 'ㅈ', 'ㅊ', 'ㅋ', 'ㅌ', 'ㅍ', 'ㅎ',
    'ㄲ', 'ㄸ', 'ㅃ', 'ㅆ', 'ㅉ', 'ㄳ', 'ㄵ', 'ㄶ', 'ㄺ', 'ㄻ', 'ㄼ', 'ㄽ', 'ㄾ', 'ㄿ', 'ㅀ', 'ㅄ',
    # 중성 모음
    'ㅏ', 'ㅐ', 'ㅑ', 'ㅒ', 'ㅓ', 'ㅔ', 'ㅕ', 'ㅖ', 'ㅗ', 'ㅘ', 'ㅙ', 'ㅚ', 'ㅛ', 'ㅜ', 'ㅝ', 'ㅞ', 'ㅟ', 'ㅠ', 'ㅡ', 'ㅢ', 'ㅣ'
]
KO_PHONEME_TO_ID = {p: i for i, p in enumerate(_KO_PHONEMES)}

class KoreanTTSDataset(Dataset):
    """[Architected] 한국어 자소 및 코덱 토큰 전용 데이터셋"""
    def __init__(self, token_dir, transcript_dict):
        """
        Args:
            token_dir: .npy 코덱 토큰이 저장된 디렉토리
            transcript_dict: { 'file_id': '텍스트내용' }
        """
        self.token_dir = token_dir
        self.file_ids = list(transcript_dict.keys())
        self.transcripts = transcript_dict

    def text_to_jamo_ids(self, text):
        """한국어 문장을 자소 단위 인덱스로 변환"""
        # "안녕하세요" -> ['ㅇ', 'ㅏ', 'ㄴ', 'ㄴ', 'ㅕ', ...]
        jamo_str = j2hcj(h2j(text))
        ids = [KO_PHONEME_TO_ID[p] for p in jamo_str if p in KO_PHONEME_TO_ID]
        ids.append(KO_PHONEME_TO_ID['EOS'])
        return torch.LongTensor(ids)

    def __getitem__(self, index):
        file_id = self.file_ids[index]
        text_ids = self.text_to_jamo_ids(self.transcripts[file_id])
        
        # 오프라인으로 저장된 토큰 로드 (.npy)
        token_path = f"{self.token_dir}/{file_id}.npy"
        audio_token = torch.from_numpy(np.load(token_path)) # [Codebooks, Time]
        
        return text_ids, audio_token, text_ids.size(0), audio_token.size(1)

    def __len__(self):
        return len(self.file_ids)

def collate_korean(batch):
    text_ids = [x[0] for x in batch]
    text_padded = torch.nn.utils.rnn.pad_sequence(text_ids, batch_first=True, padding_value=0)
    text_lengths = torch.LongTensor([x[2] for x in batch])
    
    audio_tokens = [x[1] for x in batch]
    n_codebooks = audio_tokens[0].size(0)
    max_audio_len = max([a.size(1) for a in audio_tokens])
    audio_lengths = torch.LongTensor([x[3] for x in batch])
    
    audio_padded = torch.zeros(len(batch), n_codebooks, max_audio_len, dtype=torch.long)
    for i, a in enumerate(audio_tokens):
        audio_padded[i, :, :a.size(1)] = a
        
    return text_padded, audio_padded, text_lengths, audio_lengths
