from __future__ import annotations

import argparse
import json
import queue
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from urllib import request
import wave


class PCMStreamPlayer:
    def __init__(
        self,
        backend: str = "auto",
        sample_rate: int = 24000,
        channels: int = 1,
        sample_width: int = 2,
        segment_seconds: float = 0.6,
    ):
        self.sample_rate = sample_rate
        self.channels = channels
        self.sample_width = sample_width
        self.segment_seconds = segment_seconds
        self.backend = self._resolve_backend(backend)
        self._buffer = bytearray()
        self._segment_bytes = max(
            1,
            int(self.sample_rate * self.channels * self.sample_width * self.segment_seconds),
        )
        self._closed = False

        self._ffplay_process = None
        self._sounddevice = None
        self._sounddevice_stream = None
        self._afplay_queue: queue.Queue[bytes | None] | None = None
        self._afplay_thread: threading.Thread | None = None
        self._tempdir: tempfile.TemporaryDirectory[str] | None = None

        if self.backend == "ffplay":
            self._ffplay_process = subprocess.Popen(
                [
                    "ffplay",
                    "-f",
                    "s16le",
                    "-ar",
                    str(self.sample_rate),
                    "-ac",
                    str(self.channels),
                    "-nodisp",
                    "-autoexit",
                    "-loglevel",
                    "error",
                    "-",
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        elif self.backend == "sounddevice":
            import sounddevice as sd

            self._sounddevice = sd
            self._sounddevice_stream = sd.RawOutputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype="int16",
                blocksize=0,
            )
            self._sounddevice_stream.start()
        elif self.backend == "afplay":
            self._tempdir = tempfile.TemporaryDirectory(prefix="tts_stream_playback_")
            self._afplay_queue = queue.Queue()
            self._afplay_thread = threading.Thread(target=self._afplay_worker, daemon=True)
            self._afplay_thread.start()

    def _resolve_backend(self, backend: str) -> str:
        if backend == "sounddevice":
            try:
                import sounddevice  # noqa: F401
            except Exception as exc:  # noqa: BLE001
                raise RuntimeError(
                    "sounddevice backend requested, but the sounddevice package is not available."
                ) from exc
            return "sounddevice"
        if backend != "auto":
            return backend
        if shutil.which("ffplay"):
            return "ffplay"
        try:
            import sounddevice  # noqa: F401

            return "sounddevice"
        except Exception:
            pass
        if shutil.which("afplay"):
            return "afplay"
        return "none"

    def _afplay_worker(self) -> None:
        assert self._afplay_queue is not None
        assert self._tempdir is not None
        segment_index = 0
        while True:
            pcm_bytes = self._afplay_queue.get()
            if pcm_bytes is None:
                break
            wav_path = Path(self._tempdir.name) / f"segment_{segment_index:06d}.wav"
            with wave.open(str(wav_path), "wb") as wav_file:
                wav_file.setnchannels(self.channels)
                wav_file.setsampwidth(self.sample_width)
                wav_file.setframerate(self.sample_rate)
                wav_file.writeframes(pcm_bytes)
            subprocess.run(
                ["afplay", str(wav_path)],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            segment_index += 1

    def _play_segment(self, pcm_bytes: bytes) -> None:
        if self.backend == "none" or not pcm_bytes:
            return
        if self.backend == "ffplay":
            if self._ffplay_process is not None and self._ffplay_process.stdin is not None:
                self._ffplay_process.stdin.write(pcm_bytes)
                self._ffplay_process.stdin.flush()
            return
        if self.backend == "sounddevice" and self._sounddevice_stream is not None:
            self._sounddevice_stream.write(pcm_bytes)
            return
        if self.backend == "afplay" and self._afplay_queue is not None:
            self._afplay_queue.put(bytes(pcm_bytes))

    def write(self, pcm_chunk: bytes) -> None:
        if self._closed or self.backend == "none":
            return
        self._buffer.extend(pcm_chunk)
        if self.backend == "ffplay":
            self._play_segment(bytes(self._buffer))
            self._buffer.clear()
            return
        if self.backend == "sounddevice":
            self._play_segment(bytes(self._buffer))
            self._buffer.clear()
            return
        while len(self._buffer) >= self._segment_bytes:
            segment = bytes(self._buffer[: self._segment_bytes])
            del self._buffer[: self._segment_bytes]
            self._play_segment(segment)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._buffer:
            self._play_segment(bytes(self._buffer))
            self._buffer.clear()
        if self.backend == "ffplay" and self._ffplay_process is not None:
            if self._ffplay_process.stdin is not None:
                self._ffplay_process.stdin.close()
            self._ffplay_process.wait(timeout=10)
        elif self.backend == "sounddevice" and self._sounddevice_stream is not None:
            self._sounddevice_stream.stop()
            self._sounddevice_stream.close()
        elif self.backend == "afplay":
            if self._afplay_queue is not None:
                self._afplay_queue.put(None)
            if self._afplay_thread is not None:
                self._afplay_thread.join(timeout=15)
            if self._tempdir is not None:
                self._tempdir.cleanup()


def stream_tts(
    base_url: str,
    text: str,
    output_prefix: str,
    request_id: str,
    playback_backend: str = "none",
    playback_segment_seconds: float = 0.6,
) -> tuple[Path, Path, str]:
    endpoint = f"{base_url.rstrip('/')}/v1/tts/stream"
    trace_id = f"trace-{request_id}"
    payload = {
        "request_id": request_id,
        "text": text,
        "runtime_profile": "streaming",
        "output_format": "pcm16",
        "stream": True,
        "trace": {"trace_id": trace_id},
    }
    req = request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    output_prefix_path = Path(output_prefix)
    output_prefix_path.parent.mkdir(parents=True, exist_ok=True)
    pcm_path = output_prefix_path.with_suffix(".pcm")
    wav_path = output_prefix_path.with_suffix(".wav")

    raw_bytes = bytearray()
    player = PCMStreamPlayer(
        backend=playback_backend,
        segment_seconds=playback_segment_seconds,
    )
    try:
        with request.urlopen(req) as response:
            if response.status != 200:
                raise RuntimeError(f"Streaming request failed: {response.status}")
            while True:
                chunk = response.read(4096)
                if not chunk:
                    break
                raw_bytes.extend(chunk)
                player.write(chunk)
    finally:
        player.close()

    pcm_path.write_bytes(raw_bytes)
    with wave.open(str(wav_path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(24000)
        wav_file.writeframes(raw_bytes)

    return pcm_path, wav_path, trace_id


def main() -> None:
    parser = argparse.ArgumentParser(description="PCM16 streaming TTS client example")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--text", required=True)
    parser.add_argument("--output-prefix", default="runs/client_stream_demo")
    parser.add_argument("--request-id", default="client-stream-demo")
    parser.add_argument(
        "--playback-backend",
        choices=["auto", "ffplay", "sounddevice", "afplay", "none"],
        default="none",
    )
    parser.add_argument("--playback-segment-seconds", type=float, default=0.6)
    args = parser.parse_args()

    pcm_path, wav_path, trace_id = stream_tts(
        base_url=args.base_url,
        text=args.text,
        output_prefix=args.output_prefix,
        request_id=args.request_id,
        playback_backend=args.playback_backend,
        playback_segment_seconds=args.playback_segment_seconds,
    )
    print(f"[Client] PCM stream saved to: {pcm_path}")
    print(f"[Client] WAV wrapper saved to: {wav_path}")
    print(f"[Client] Trace id: {trace_id}")


if __name__ == "__main__":
    main()
