import hashlib
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

from test_wav_cue_receipt import chunk, fixture
from wav_loop_receipt import review, inventory


def sample(rate, loops):
    raw = fixture(rate, None)
    body = raw[8:]
    if loops is not None:
        body += chunk(b"smpl", struct.pack("<9I", 0, 0, round(1e9/rate),
                      60, 0, 0, 0, len(loops), 0) +
                      b"".join(struct.pack("<6I", *loop) for loop in loops))
    return b"RIFF" + struct.pack("<I", len(body)) + body


LOOP = (1, 0, 64, 195, 0, 0)


class LoopTests(unittest.TestCase):
    def test_same_pcm_separate_loop_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/"a.wav", Path(tmp)/"b.wav"
            a.write_bytes(sample(16000, [LOOP]))
            pin = hashlib.sha256(a.read_bytes()).hexdigest()
            for loops, match in [([LOOP], True), (None, False), ([], False),
                                 ([(1,0,64,196,0,0)], False),
                                 ([(1,1,64,195,0,3)], False)]:
                b.write_bytes(sample(16000, loops))
                r = review(a, b, pin)
                self.assertTrue(r["pcm_bytes_match"])
                self.assertEqual(r["matches"], match)
            with self.assertRaises(ValueError):
                review(a, b, "0"*64)
            for loops in [[LOOP, LOOP], [(1,0,64,8000,0,0)], [(1,9,64,195,0,0)]]:
                b.write_bytes(sample(16000, loops))
                with self.assertRaises(ValueError):
                    inventory(b)

    @unittest.skipUnless(shutil.which("ffmpeg"), "native ffmpeg")
    def test_native_stream_copy_loses_sample_loops(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rate in (8000, 16000, 48000):
                a = root/f"{rate}-a.wav"
                a.write_bytes(sample(rate, [LOOP]))
                pin = hashlib.sha256(a.read_bytes()).hexdigest()
                for options in ([], ["-map_metadata", "0"]):
                    b = root/f"{rate}-{len(options)}.wav"
                    subprocess.run(["ffmpeg", "-v", "error", "-i", str(a),
                                    "-c:a", "copy", *options, str(b)],
                                   check=True, timeout=20)
                    r = review(a, b, pin)
                    self.assertTrue(r["pcm_bytes_match"] and r["sample_shape_matches"])
                    self.assertEqual(r["received_loops"], [])
                    self.assertFalse(r["matches"])
                    self.assertEqual(hashlib.sha256(a.read_bytes()).hexdigest(), pin)
