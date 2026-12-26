import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
import wave

from bwf_origin_review import compare, read


def synthetic(path, samples=4096):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(96000)
        w.writeframes(struct.pack(f"<{samples}h", *[(i*17 % 1000)-500 for i in range(samples)]))


class BWFOriginTest(unittest.TestCase):
    def test_absent_reference_does_not_mean_zero_and_invalid_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"input.wav"
            synthetic(path)
            r = compare(path, path)
            self.assertTrue(r["pcm_matches"])
            self.assertEqual(r["origin_state"], "unknown")
            self.assertFalse(r["matched"])
            path.write_bytes(path.read_bytes()[:-1])
            with self.assertRaises(ValueError):
                read(path)

    def test_duplicate_and_odd_unknown_chunk(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"input.wav"
            synthetic(path)
            raw = path.read_bytes()
            def insert(chunk):
                body = raw[8:12] + chunk + raw[12:]
                path.write_bytes(b"RIFF" + struct.pack("<I", len(body)) + body)
            insert(b"JUNK" + struct.pack("<I", 1) + b"x" + b"\0")
            self.assertEqual(read(path)["frames"], 4096)
            insert(raw[12:36])  # duplicate 16-byte fmt chunk, including header
            with self.assertRaises(ValueError):
                read(path)
            insert(b"bext" + struct.pack("<I", 2) + b"ab")
            with self.assertRaises(ValueError):
                read(path)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                         "optional FFmpeg/ffprobe unavailable")
    def test_native_bext_and_same_pcm_remux(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root/"base.wav"
            synthetic(base)
            def convert(source, name, *args):
                target = root/name
                subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(source),
                                "-c:a", "copy", *args, str(target)], capture_output=True,
                               check=True, timeout=20)
                return target
            zero = convert(base, "zero.wav", "-write_bext", "1", "-metadata", "time_reference=0")
            one = convert(base, "one.wav", "-write_bext", "1", "-metadata", "time_reference=96000")
            high = convert(base, "high.wav", "-write_bext", "1", "-metadata", "time_reference=4294967392")
            stripped = convert(high, "stripped.wav", "-map_metadata", "-1", "-write_bext", "1")
            absent = convert(high, "absent.wav", "-write_bext", "0")
            for path, expected in [(zero, 0), (one, 96000), (high, 4294967392),
                                   (stripped, 0), (absent, None)]:
                with self.subTest(path=path.name):
                    o = read(path)
                    self.assertEqual(o["time_reference_samples"], expected)
                    self.assertEqual(o["pcm_sha256"], read(base)["pcm_sha256"])
                    raw = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                                                   "format_tags=time_reference", "-of", "json", str(path)],
                                                  text=True, timeout=20)
                    tag = json.loads(raw)["format"].get("tags", {}).get("time_reference")
                    self.assertEqual(tag, None if expected is None else str(expected))
            self.assertTrue(compare(zero, zero)["matched"])
            self.assertEqual(compare(zero, one)["seconds_delta_if_common_origin"], "1")
            self.assertEqual(compare(high, stripped)["sample_delta"], -4294967392)
            self.assertEqual(compare(high, absent)["origin_state"], "unknown")
            self.assertFalse(compare(high, absent)["matched"])
