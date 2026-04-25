import torch
import os

def save_checkpoint(model, optimizer, epoch, loss, path="checkpoints"):
    """모델 학습 상태 저장"""
    if not os.path.exists(path):
        os.makedirs(path)
    
    file_path = os.path.join(path, f"checkpoint_epoch_{epoch}.pth")
    torch.save({
        'epoch': epoch,
        'model_state_dict': model.state_dict(),
        'optimizer_state_dict': optimizer.state_dict(),
        'loss': loss,
    }, file_path)
    print(f"체크포인트 저장 완료: {file_path}")

def load_checkpoint(path, model, optimizer=None):
    """모델 학습 상태 로드"""
    checkpoint = torch.load(path)
    model.load_state_dict(checkpoint['model_state_dict'])
    if optimizer:
        optimizer.load_state_dict(checkpoint['optimizer_state_dict'])
    return checkpoint['epoch'], checkpoint['loss']
