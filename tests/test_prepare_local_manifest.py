import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/python"))
import json
from pathlib import Path
import shutil
import tempfile
import unittest
import wave

from prepare_local_manifest import prepare_local_manifest


@unittest.skipUnless(shutil.which('ffmpeg'), 'ffmpeg required')
class LocalManifestTests(unittest.TestCase):
    def test_manifest_uses_exact_frames_and_content_id(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root/'fixture.wav'
            with wave.open(str(src), 'wb') as stream:
                stream.setparams((2,2,48000,0,'NONE','not compressed'))
                stream.writeframes(b'\0' * 4 * 48011)
            data = prepare_local_manifest([{'path':str(src),'title':'test'}], root, 'ffmpeg')
            record = data['media'][0]
            self.assertEqual(record['sample_count'], 48011)
            self.assertEqual(record['id'], record['source_sha256'][:20])
            self.assertEqual(record['source'], 'fixture.wav')
            self.assertIsNone(record['wem_sha256'])

if __name__ == '__main__': unittest.main()
