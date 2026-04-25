import torch
from torch import nn
from transformers import GPT2Config, GPT2Model

class SemanticStage(nn.Module):
    """Stage 1: 텍스트에서 음성 골격(Layer 0)을 생성하는 AR 모델"""
    def __init__(self, config):
        super().__init__()
        self.phoneme_emb = nn.Embedding(config.n_phonemes, config.d_model)
        self.audio_emb = nn.Embedding(config.n_audio_tokens, config.d_model)
        
        gpt_cfg = GPT2Config(
            vocab_size=config.d_model, n_embd=config.d_model,
            n_layer=config.s1_layers, n_head=config.s1_heads
        )
        self.transformer = GPT2Model(gpt_cfg)
        self.head = nn.Linear(config.d_model, config.n_audio_tokens)

    def forward(self, p_ids, a_ids_l0):
        p_emb = self.phoneme_emb(p_ids)
        a_emb = self.audio_emb(a_ids_l0)
        
        full_input = torch.cat([p_emb, a_emb], dim=1)
        hidden = self.transformer(inputs_embeds=full_input).last_hidden_state
        
        # 오디오 부분의 다음 토큰 로짓 반환
        return self.head(hidden[:, p_ids.size(1):-1, :])

class AcousticStage(nn.Module):
    """Stage 2: 골격(Layer 0)을 바탕으로 나머지 디테일(Layer 1-7)을 완성하는 Refiner"""
    def __init__(self, config):
        super().__init__()
        self.l0_emb = nn.Embedding(config.n_audio_tokens, config.d_model)
        
        gpt_cfg = GPT2Config(
            vocab_size=config.d_model, n_embd=config.d_model,
            n_layer=config.s2_layers, n_head=config.s2_heads
        )
        self.transformer = GPT2Model(gpt_cfg)
        
        # 7개의 오디오 레이어 각각을 위한 출력 헤드
        self.heads = nn.ModuleList([
            nn.Linear(config.d_model, config.n_audio_tokens) for _ in range(config.n_codebooks - 1)
        ])

    def forward(self, a_ids_l0):
        # Layer 0 토큰을 입력으로 받아 인코딩
        hidden = self.transformer(inputs_embeds=self.l0_emb(a_ids_l0)).last_hidden_state
        
        # 각 레이어별 로짓을 스택하여 반환 [7, B, T, V]
        logits = [head(hidden) for head in self.heads]
        return torch.stack(logits)

class ModernTTSModel(nn.Module):
    """[Senior Architect's 2-Stage Model]"""
    def __init__(self, config):
        super().__init__()
        self.semantic = SemanticStage(config)
        self.acoustic = AcousticStage(config)
        self.n_codebooks = config.n_codebooks

    def forward(self, p_ids, a_ids=None):
        """
        학습 시: Stage 1과 Stage 2의 Loss를 동시에 계산하기 위해 모든 로짓 반환
        """
        if a_ids is not None:
            # Stage 1: Layer 0 AR 예측
            s1_logits = self.semantic(p_ids, a_ids[:, 0, :])
            
            # Stage 2: Layer 1-7 NAR 예측
            s2_logits = self.acoustic(a_ids[:, 0, :])
            
            return s1_logits, s2_logits
        return None
