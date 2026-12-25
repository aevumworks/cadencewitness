from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from audio_channel_receipt import compare, main
from audio_channel_replay import fixture


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class AudioChannelReceiptTest(unittest.TestCase):
    def test_real_lossless_routing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.wav"
            fixture(source)
            cases = {"reference": None, "reencoded": None,
                "swap": "pan=stereo|c0=c1|c1=c0",
                "duplicate": "pan=stereo|c0=c0|c1=c0",
                "mono": "pan=mono|c0=c0", "short": "atrim=end_sample=24000"}
            for name, expression in cases.items():
                args = ["ffmpeg", "-v", "error", "-i", str(source)]
                if expression:
                    args += ["-af", expression]
                subprocess.run(args + ["-c:a", "flac", str(root / (name+".flac"))], check=True)
            reference = root / "reference.flac"
            def result(name):
                return compare(reference, root / (name+".flac"))
            self.assertTrue(result("reencoded")["matched"])
            self.assertTrue(result("swap")["exact_channel_swap"])
            self.assertEqual(result("duplicate")["changed_channels"], ["right"])
            self.assertFalse(result("short")["sample_count_match"])
            self.assertEqual(main([str(reference), str(root / "mono.flac")]), 2)
            self.assertEqual(main([str(reference), str(root / "missing.flac")]), 2)
