import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/python"))
import argparse
import json
import math
import shutil
import tempfile
import unittest
import wave
from pathlib import Path
from array import array
from unittest.mock import patch
from normalize import measure, gain_plan, normalize_pcm, verify_pcm, choose_adjustment, sha, normalize_record

FFMPEG = shutil.which('ffmpeg')

class NormalizeTests(unittest.TestCase):
    def test_static_attenuation_when_crest_is_safe(self):
        gain, limit = gain_plan(-8, 0.5, -16, -2)
        self.assertEqual(gain, -8)
        self.assertFalse(limit)

    def test_transients_need_ceiling_when_amplifying(self):
        self.assertEqual(gain_plan(-26, -3, -16, -2), (10, True))

    def test_ceiling_feedback_and_gain_correction(self):
        gain, ceiling = choose_adjustment(-16, -17.2, -0.5, 10, -2)
        self.assertAlmostEqual(gain, 11.2)
        self.assertLess(ceiling, -2)

    def test_cached_normalization_rejects_changed_encoding_metadata(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source_dir, output_dir = root / 'source', root / 'output'
            source_dir.mkdir()
            (output_dir / 'media').mkdir(parents=True)
            source, wem = source_dir / 'fixture.wav', output_dir / 'media/fixture.wem'
            source.write_bytes(b'synthetic source fixture')
            wem.write_bytes(b'synthetic encoded fixture')
            record = {'id': 'fixture', 'source': source.name, 'source_sha256': sha(source),
                      'source_bytes': source.stat().st_size, 'wem': wem.name,
                      'wem_sha256': None, 'wem_bytes': 0, 'sample_count': 48000,
                      'sample_rate': 48000, 'channels': 2, 'quality': 6}
            cached = {**record, 'wem_sha256': sha(wem), 'wem_bytes': wem.stat().st_size,
                      'normalization': {'target_lufs': -16.0, 'previous_wem_sha256': None,
                                        'previous_wem_bytes': 0}}
            sidecar = wem.with_suffix('.json')
            sidecar.write_text(json.dumps(cached), encoding='utf-8')
            args = argparse.Namespace(source_dir=source_dir, output=output_dir, target=-16.0)
            before = (wem.read_bytes(), sidecar.read_bytes())
            with patch('normalize.measure', side_effect=AssertionError('cache should not encode')):
                self.assertEqual(normalize_record(record, args), cached)
                for field, value in (('sample_count', 96000), ('quality', 9),
                                     ('sample_rate', 44100), ('channels', 1), ('wem_bytes', 99)):
                    with self.subTest(field=field), self.assertRaises(ValueError):
                        normalize_record({**record, field: value}, args)
            self.assertEqual((wem.read_bytes(), sidecar.read_bytes()), before)
            bad_cache = {**cached, 'wem_bytes': cached['wem_bytes'] + 1}
            sidecar.write_text(json.dumps(bad_cache), encoding='utf-8')
            with self.assertRaises(ValueError):
                normalize_record(record, args)
            self.assertEqual(wem.read_bytes(), before[0])

    @unittest.skipUnless(FFMPEG, 'ffmpeg required')
    def test_actual_measured_pcm_equalization(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            for level in (0.05, 0.7):
                src = base / 'input.wav'
                out = base / 'output.wav'
                frames = 96_000
                with wave.open(str(src), 'wb') as file:
                    file.setparams((2, 2, 48000, 0, 'NONE', 'not compressed'))
                    signal = array('h')
                    for i in range(frames):
                        sample = int(level * 32767 * math.sin(2 * math.pi * 440 * i / 48000))
                        signal.extend((sample, sample))
                    file.writeframes(signal.tobytes())
                previous = sha(src)
                original = measure(FFMPEG, src)
                gain, limit = gain_plan(original.integrated, original.true_peak, -16, -2)
                normalize_pcm(FFMPEG, src, out, frames, gain, -2, limit)
                actual = measure(FFMPEG, out)
                verify_pcm(out, frames)
                self.assertAlmostEqual(actual.integrated, -16, delta=.4)
                self.assertLessEqual(actual.true_peak, -1)
                self.assertEqual(sha(src), previous)

    @unittest.skipUnless(FFMPEG, 'ffmpeg required')
    def test_peak_limiter_preserves_duration_and_loudness(self):
        with tempfile.TemporaryDirectory() as temp:
            src, out = Path(temp) / 'clicks.wav', Path(temp) / 'limited.wav'
            frames = 48000 * 3 + 111
            signal = array('h')
            for i in range(frames):
                # Low test tone with isolated mechanical impulses, not music.
                sample = 32000 if i in (48000, 96000) else int(800 * math.sin(2 * math.pi * 440 * i / 48000))
                signal.extend((sample, sample))
            with wave.open(str(src), 'wb') as file:
                file.setparams((2, 2, 48000, 0, 'NONE', 'not compressed'))
                file.writeframes(signal.tobytes())
            original = measure(FFMPEG, src)
            gain, limit = gain_plan(original.integrated, original.true_peak, -16, -2)
            self.assertTrue(limit)
            normalize_pcm(FFMPEG, src, out, frames, gain, -2, limit)
            verify_pcm(out, frames)
            actual = measure(FFMPEG, out)
            self.assertAlmostEqual(actual.integrated, -16, delta=.5)
            self.assertLessEqual(actual.true_peak, -1)

if __name__ == '__main__':
    unittest.main()
