import torch
from encodec import EncodecModel
from encodec.utils import convert_audio

class CodecInterface:
    """Meta의 EnCodec을 사용하여 음성을 이산 토큰으로 변환 및 복원"""
    def __init__(self, device='cpu'):
        self.device = device
        # 24kHz 모델 로드
        self.model = EncodecModel.encodec_model_24khz().to(device)
        self.model.eval()

    def load_audio(self, wav_path):
        """Load audio file and normalize it to the model sample rate."""
        import librosa

        wav, _ = librosa.load(wav_path, sr=self.model.sample_rate)
        wav = torch.from_numpy(wav).float()
        if wav.dim() == 1:
            wav = wav.unsqueeze(0)  # [Channels, Time]
        elif wav.dim() == 2 and wav.size(0) > 1:
            wav = wav.mean(0, keepdim=True)
        return wav, self.model.sample_rate

    def encode_audio(self, wav, sample_rate):
        """Encode a waveform tensor into discrete EnCodec tokens."""
        if not torch.is_tensor(wav):
            wav = torch.as_tensor(wav)
        wav = wav.float()
        if wav.dim() == 1:
            wav = wav.unsqueeze(0).unsqueeze(0)  # [1, 1, Time]
        elif wav.dim() == 2:
            wav = wav.unsqueeze(0)  # [1, Channels, Time]
        elif wav.dim() != 3:
            raise ValueError(f"Unexpected waveform shape: {tuple(wav.shape)}")

        if wav.size(1) > 1:
            wav = wav.mean(dim=1, keepdim=True)

        if sample_rate != self.model.sample_rate:
            wav = convert_audio(
                wav, sample_rate, self.model.sample_rate, self.model.channels
            )

        wav = wav.to(self.device)
        with torch.no_grad():
            frames = self.model.encode(wav)
            tokens = frames[0][0]
        return tokens

    def encode(self, wav_path):
        """WAV 파일을 이산 토큰 시퀀스로 인코딩"""
        wav, sample_rate = self.load_audio(wav_path)
        return self.encode_audio(wav, sample_rate)

    def decode(self, tokens):
        """이산 토큰을 다시 오디오로 복원"""
        # tokens shape: [Batch, Codebook, Time]
        with torch.no_grad():
            frames = [(tokens, None)]
            wav = self.model.decode(frames)
        return wav.squeeze(0)
