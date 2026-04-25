import os
import torch
import numpy as np
from tqdm import tqdm
from src.codec import CodecInterface
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing

def process_single_file(wav_path, output_dir, device):
    """
    [Architect's Worker] 개별 프로세스에서 실행되는 전처리 단위 함수.
    각 프로세스는 독립적인 CodecInterface를 생성하여 모델 충돌을 방지합니다.
    """
    try:
        # 프로세스마다 모델 로드 (메모리 효율을 위해 로컬에서 생성)
        # 전역 변수로 공유 시 CUDA/MPS 에러가 발생할 수 있음
        codec = CodecInterface(device=device)
        
        file_id = os.path.splitext(os.path.basename(wav_path))[0]
        output_path = os.path.join(output_dir, f"{file_id}.npy")
        
        # 이미 존재하면 스킵 (중단 후 재시작 지원)
        if os.path.exists(output_path):
            return True

        tokens = codec.encode(wav_path) # [1, 8, Time]
        token_np = tokens.squeeze(0).cpu().numpy()
        np.save(output_path, token_np)
        return True
    except Exception as e:
        print(f"\n[Error] {wav_path} 처리 실패: {e}")
        return False

def preprocess_audio_parallel(wav_dir, output_dir, num_workers=None, device='cpu'):
    """
    [Architect's Orchestrator] 멀티프로세싱 기반 병렬 전처리 엔진.
    """
    os.makedirs(output_dir, exist_ok=True)
    
    wav_files = [os.path.join(wav_dir, f) for f in os.listdir(wav_dir) if f.endswith('.wav')]
    total_files = len(wav_files)
    
    if num_workers is None:
        num_workers = max(1, multiprocessing.cpu_count() - 1)
        
    print(f"[Architect's Report] 병렬 전처리 가동 (Workers: {num_workers}, Device: {device})")
    print(f"대상 파일: {total_files}개")

    # [Note] GPU(MPS/CUDA) 사용 시 프로세스 간 공유 이슈가 있으므로 
    # 병렬 처리 시에는 'cpu' 사용을 권장하거나 프로세스 당 하나씩 할당해야 함.
    # 전처리는 CPU 연산 비중이 높으므로 CPU 병렬화가 가장 안정적입니다.
    
    with ProcessPoolExecutor(max_workers=num_workers) as executor:
        futures = [executor.submit(process_single_file, wav, output_dir, device) for wav in wav_files]
        
        for _ in tqdm(as_completed(futures), total=total_files, desc="Preprocessing"):
            pass

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Parallel Neural Codec Preprocessing")
    parser.add_argument("--wav_dir", type=str, required=True, help="Path to original .wav files")
    parser.add_argument("--out_dir", type=str, default="data/tokens", help="Path to save .npy tokens")
    parser.add_argument("--workers", type=int, default=None, help="Number of parallel workers")
    parser.add_argument("--device", type=str, default="cpu", help="Device to use (cpu recommended for parallel)")
    args = parser.parse_args()

    preprocess_audio_parallel(args.wav_dir, args.out_dir, args.workers, args.device)
