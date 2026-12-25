import copy
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import wave
from aac_receipt import compare, parse, read


def fixture():
    hash_value = "SHA256:" + "a" * 64
    return {"streams": [{"codec_name": "aac", "sample_rate": "48000",
                         "channels": 1, "time_base": "1/48000", "extradata_hash": hash_value}],
            "packets": [{"pts": -1024, "dts": -1024, "duration": 1024, "data_hash": hash_value,
                         "side_data_list": [{"side_data_type": "Skip Samples", "skip_samples": 1024,
                                             "discard_padding": 0}]}]}


class AacReceiptTests(unittest.TestCase):
    def test_orthogonal_changes(self):
        a = fixture()
        base = parse(a)
        self.assertTrue(compare(base, base)["matched"])
        b = copy.deepcopy(a)
        b["streams"][0]["time_base"] = "1/96000"
        b["packets"][0].update(pts=-2048, dts=-2048, duration=2048)
        self.assertTrue(compare(base, parse(b))["matched"])
        del b["packets"][0]["side_data_list"]
        r = compare(base, parse(b))
        self.assertTrue(r["same_packet_payloads"])
        self.assertTrue(r["same_packet_times"])
        self.assertFalse(r["same_reported_sample_trims"])
        self.assertEqual(r["changed_trim_packet_indices"], [0])
        self.assertFalse(r["matched"])
        b["packets"][0]["data_hash"] = "SHA256:" + "b" * 64
        self.assertFalse(compare(base, parse(b))["same_packet_payloads"])
        for key, value in (("duration", 0), ("pts", "N/A"), ("data_hash", "unknown")):
            b = copy.deepcopy(a)
            b["packets"][0][key] = value
            with self.assertRaises(ValueError):
                parse(b)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                         "optional FFmpeg and ffprobe")
    def test_actual_aac_roundtrip(self):
        version = subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[0]
        if not version.startswith("ffmpeg version 7.1.6"):
            self.skipTest("actual experiment pinned to FFmpeg 7.1.6")
        with TemporaryDirectory() as td:
            root = Path(td)
            source, original, adts, roundtrip = (root / n for n in ("a.wav", "a.m4a", "b.aac", "b.m4a"))
            samples = [0] * 8192
            samples[2048] = 24000
            with wave.open(str(source), "wb") as stream:
                stream.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
                stream.writeframes(struct.pack("<8192h", *samples))

            def run(*args):
                return subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error",
                                                *map(str, args)], timeout=30)

            run("-i", source, "-c:a", "aac", "-b:a", "128k", original)
            run("-i", original, "-c:a", "copy", "-f", "adts", adts)
            run("-i", adts, "-c:a", "copy", "-bsf:a", "aac_adtstoasc", roundtrip)
            before = original.read_bytes(), roundtrip.read_bytes()
            self.assertTrue(compare(read(original, 0), read(original, 0))["matched"])
            result = compare(read(original, 0), read(roundtrip, 0))
            self.assertFalse(result["matched"])
            self.assertTrue(result["same_packet_payloads"])
            self.assertEqual(result["changed_trim_packet_indices"], [0])
            self.assertEqual(result["changed_time_packet_indices"], list(range(9)))
            for path, expected in ((original, 0), (roundtrip, 1), (root / "absent", 2)):
                cp = subprocess.run([sys.executable, str(Path(__file__).with_name("aac_receipt.py")),
                                     str(original), str(path)], capture_output=True, timeout=30)
                self.assertEqual(cp.returncode, expected, cp.stderr)
                json.loads(cp.stdout)
            self.assertEqual((original.read_bytes(), roundtrip.read_bytes()), before)
