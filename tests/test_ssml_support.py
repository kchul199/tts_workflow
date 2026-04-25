import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import torch
from scipy.io import wavfile

from services.tts.frontends.korean_text_frontend import KoreanTextFrontend
from services.tts.ssml import (
    SSMLAudio,
    SSMLBreak,
    SSMLMark,
    SSMLSpeechSegment,
    load_phoneme_lexicon,
    parse_ssml_document,
    render_ssml_document,
    resolve_phoneme_override,
)
from services.tts.types import AudioBatch
from src.data import KO_PHONEME_TO_ID


class TestSSMLSupport(unittest.TestCase):
    def test_parse_ssml_document(self):
        document = parse_ssml_document(
            "<speak>안녕하세요<break time='500ms'/><sub alias='TTS'>tts</sub><mark name='m1'/></speak>"
        )
        self.assertTrue(any(isinstance(op, SSMLSpeechSegment) for op in document.operations))
        self.assertTrue(any(isinstance(op, SSMLBreak) for op in document.operations))
        self.assertTrue(any(isinstance(op, SSMLMark) for op in document.operations))

    def test_parse_phoneme_and_audio_tags(self):
        document = parse_ssml_document(
            "<speak><phoneme ph='ㄷ ㅔ ㅇ ㅣ ㅌ ㅓ'>data</phoneme><audio src='cue.wav'/></speak>"
        )
        phoneme_segment = next(op for op in document.operations if isinstance(op, SSMLSpeechSegment))
        audio_insert = next(op for op in document.operations if isinstance(op, SSMLAudio))
        self.assertEqual(phoneme_segment.text, "data")
        self.assertEqual(phoneme_segment.phoneme_override, "ㄷ ㅔ ㅇ ㅣ ㅌ ㅓ")
        self.assertEqual(audio_insert.src, "cue.wav")

    def test_parse_audio_fade_and_mix_attributes(self):
        document = parse_ssml_document(
            "<speak><audio src='cue.wav' fadeIn='50ms' fadeOut='75ms' mix='overlay' mixOverlap='120ms'/></speak>"
        )
        audio_insert = next(op for op in document.operations if isinstance(op, SSMLAudio))
        self.assertEqual(audio_insert.fade_in_ms, 50)
        self.assertEqual(audio_insert.fade_out_ms, 75)
        self.assertEqual(audio_insert.mix_mode, "overlay")
        self.assertEqual(audio_insert.mix_overlap_ms, 120)

    def test_render_ssml_document(self):
        document = parse_ssml_document("<speak>안녕<break time='100ms'/>하세요</speak>")

        def fake_synthesize(segment: SSMLSpeechSegment) -> AudioBatch:
            n_samples = max(1, len(segment.text) * 100)
            waveform = torch.ones(1, n_samples, dtype=torch.float32) * 0.1
            return AudioBatch(waveform=waveform, sample_rate=24000, metadata={"segment_text": segment.text})

        audio = render_ssml_document(document, synthesize_segment=fake_synthesize)
        self.assertEqual(audio.sample_rate, 24000)
        self.assertGreater(audio.waveform.size(-1), 0)
        self.assertEqual(audio.metadata["input_format"], "ssml")
        self.assertEqual(audio.metadata["ssml_break_count"], 1)

    def test_render_ssml_document_with_audio_insert(self):
        with TemporaryDirectory() as tmpdir:
            asset_dir = Path(tmpdir) / "assets"
            asset_dir.mkdir(parents=True, exist_ok=True)
            clip_path = asset_dir / "cue.wav"
            wavfile.write(
                str(clip_path),
                24000,
                (torch.ones(2400, dtype=torch.float32).numpy() * 32767.0).astype("int16"),
            )
            document = parse_ssml_document("<speak>안녕<audio src='cue.wav'/></speak>")

            def fake_synthesize(segment: SSMLSpeechSegment) -> AudioBatch:
                n_samples = max(1, len(segment.text) * 100)
                waveform = torch.ones(1, n_samples, dtype=torch.float32) * 0.1
                return AudioBatch(waveform=waveform, sample_rate=24000, metadata={"segment_text": segment.text})

            audio = render_ssml_document(
                document,
                synthesize_segment=fake_synthesize,
                asset_base_dir=asset_dir,
            )
            self.assertEqual(audio.metadata["ssml_audio_insert_count"], 1)
            self.assertEqual(audio.metadata["ssml_inserted_audio_sources"], [str(clip_path.resolve())])
            self.assertGreater(audio.waveform.size(-1), len("안녕") * 100)

    def test_render_ssml_document_with_audio_overlay_mix(self):
        with TemporaryDirectory() as tmpdir:
            asset_dir = Path(tmpdir) / "assets"
            asset_dir.mkdir(parents=True, exist_ok=True)
            clip_path = asset_dir / "overlay.wav"
            wavfile.write(
                str(clip_path),
                1000,
                (torch.ones(1000, dtype=torch.float32).numpy() * 32767.0).astype("int16"),
            )
            document = parse_ssml_document(
                "<speak>가<audio src='overlay.wav' mix='overlay' mixOverlap='500ms' fadeIn='100ms' fadeOut='100ms'/></speak>"
            )

            def fake_synthesize(segment: SSMLSpeechSegment) -> AudioBatch:
                waveform = torch.ones(1, 1000, dtype=torch.float32) * 0.1
                return AudioBatch(waveform=waveform, sample_rate=1000, metadata={"segment_text": segment.text})

            audio = render_ssml_document(
                document,
                synthesize_segment=fake_synthesize,
                sample_rate=1000,
                asset_base_dir=asset_dir,
            )
            self.assertEqual(audio.metadata["ssml_audio_overlay_count"], 1)
            self.assertEqual(audio.waveform.size(-1), 1500)
            event = audio.metadata["ssml_inserted_audio_events"][0]
            self.assertEqual(event["mix_mode"], "overlay")
            self.assertEqual(event["mix_overlap_ms"], 500)
            self.assertEqual(event["fade_in_ms"], 100)
            self.assertEqual(event["fade_out_ms"], 100)
            self.assertEqual(event["start_sample"], 500)
            self.assertLess(float(audio.waveform[0, 500]), 1.05)
            self.assertLess(float(audio.waveform[0, -1]), 0.05)

    def test_render_ssml_document_rejects_audio_escape(self):
        with TemporaryDirectory() as tmpdir:
            asset_dir = Path(tmpdir) / "assets"
            asset_dir.mkdir(parents=True, exist_ok=True)
            outside_clip = Path(tmpdir) / "outside.wav"
            wavfile.write(
                str(outside_clip),
                24000,
                (torch.ones(2400, dtype=torch.float32).numpy() * 32767.0).astype("int16"),
            )
            document = parse_ssml_document("<speak><audio src='../outside.wav'/></speak>")

            with self.assertRaisesRegex(ValueError, "escapes the configured SSML asset base dir"):
                render_ssml_document(
                    document,
                    synthesize_segment=lambda segment: AudioBatch(
                        waveform=torch.zeros(1, 0, dtype=torch.float32),
                        sample_rate=24000,
                        metadata={},
                    ),
                    asset_base_dir=asset_dir,
                )

    def test_frontend_applies_phoneme_override(self):
        frontend = KoreanTextFrontend()
        condition = frontend.encode("데이터", metadata={"phoneme_override": "ㄷ ㅔ ㅇ ㅣ ㅌ ㅓ"})
        self.assertEqual(int(condition.tokens[0, 0]), KO_PHONEME_TO_ID["ㄷ"])
        self.assertTrue(condition.metadata["phoneme_override_applied"])

    def test_phoneme_lexicon_resolution(self):
        with TemporaryDirectory() as tmpdir:
            lexicon_path = Path(tmpdir) / "phoneme_lexicon.yaml"
            lexicon_path.write_text("entries:\n  data_en: \"ㄷ ㅔ ㅇ ㅣ ㅌ ㅓ\"\n", encoding="utf-8")
            lexicon = load_phoneme_lexicon(lexicon_path)
            resolved, source = resolve_phoneme_override("data_en", surface_text="data", lexicon=lexicon)
            self.assertEqual(resolved, "ㄷ ㅔ ㅇ ㅣ ㅌ ㅓ")
            self.assertEqual(source, "lexicon")

    def test_phoneme_lexicon_resolution_prefers_direct_sequence(self):
        lexicon = {"ㄷ ㅔ ㅇ ㅣ ㅌ ㅓ": "ㅂ ㅏ ㄲ ㅜ ㅁ"}
        resolved, source = resolve_phoneme_override("ㄷ ㅔ ㅇ ㅣ ㅌ ㅓ", surface_text="data", lexicon=lexicon)
        self.assertEqual(resolved, "ㄷ ㅔ ㅇ ㅣ ㅌ ㅓ")
        self.assertEqual(source, "direct")


if __name__ == "__main__":
    unittest.main()
