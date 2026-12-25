import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from audio_role_receipt import read_candidate, read_contract, receipt


def run(*args):
    subprocess.run(args, check=True, capture_output=True, timeout=30)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                     "requires FFmpeg and ffprobe")
class AudioRoleReceiptTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.sources = []
        for i, frequency in enumerate((440, 880)):
            path = self.root / f"signal-{i}.flac"
            run("ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                f"sine=frequency={frequency}:duration=1:sample_rate=48000",
                "-c:a", "flac", str(path))
            self.sources.append(path)
        self.contract = self.root / "approved.json"
        self.contract.write_text(json.dumps([
            {"audio": self.sources[0].name, "language": "eng", "default": True},
            {"audio": self.sources[1].name, "language": "jpn", "default": False}
        ]))

    def mux(self, order, labels, defaults, name):
        target = self.root / (name + ".mka")
        cmd = ["ffmpeg", "-v", "error"]
        for i in order:
            cmd += ["-i", str(self.sources[i])]
        for i in range(len(order)):
            cmd += ["-map", f"{i}:a:0"]
        cmd += ["-c", "copy", "-default_mode", "passthrough"]
        for i, (label, default) in enumerate(zip(labels, defaults)):
            cmd += [f"-metadata:s:a:{i}", f"language={label}",
                    f"-disposition:a:{i}", "default" if default else "0"]
        run(*cmd, str(target))
        return target

    def test_real_remux_roles_and_reordering(self):
        approved = read_contract(self.contract)
        cases = [
            ("baseline", [0, 1], ["eng", "jpn"], [1, 0], "matches"),
            ("reordered", [1, 0], ["jpn", "eng"], [0, 1], "matches"),
            ("default", [0, 1], ["eng", "jpn"], [0, 1], "differs"),
            ("language", [0, 1], ["jpn", "eng"], [1, 0], "differs"),
            ("duplicate", [0, 0], ["eng", "jpn"], [1, 0], "unverified"),
            ("missing", [0], ["eng"], [1], "differs"),
        ]
        for case, order, labels, defaults, wanted in cases:
            with self.subTest(case=case):
                target = self.mux(order, labels, defaults, case)
                before = hashlib.sha256(target.read_bytes()).digest()
                result = receipt(approved, read_candidate(target))
                self.assertEqual(result["status"], wanted)
                if case == "reordered":
                    self.assertEqual(result["matching_candidate_ordinals"], [[1], [0]])
                if case == "default":
                    self.assertEqual([x["fields"] for x in result["metadata_changes"]],
                                     [["default"], ["default"]])
                if case == "duplicate":
                    self.assertEqual(result["ambiguous_approved_tracks"], [0])
                self.assertEqual(hashlib.sha256(target.read_bytes()).digest(), before)

    def test_cli_exit_and_unsupported(self):
        script = Path(__file__).with_name("audio_role_receipt.py")
        good = self.mux([0, 1], ["eng", "jpn"], [1, 0], "good")
        wrong = self.mux([0, 1], ["eng", "jpn"], [0, 1], "wrong")
        duplicate = self.mux([0, 0], ["eng", "jpn"], [1, 0], "duplicate")
        pcm = self.root / "pcm.wav"
        run("ffmpeg", "-v", "error", "-i", str(self.sources[0]), "-c:a", "pcm_s16le", str(pcm))
        for target, wanted in ((good, 0), (wrong, 1), (duplicate, 2), (pcm, 2)):
            result = subprocess.run([sys.executable, str(script), str(self.contract),
                                     str(target)], capture_output=True, timeout=60)
            self.assertEqual(result.returncode, wanted, result.stderr)
            self.assertNotIn(b"sha256", result.stdout.lower())

    def test_stereo_channel_identity_is_ordered(self):
        original = self.root / "stereo.flac"
        reversed_audio = self.root / "reversed.flac"
        run("ffmpeg", "-v", "error", "-i", str(self.sources[0]), "-i",
            str(self.sources[1]), "-filter_complex",
            "[0:a][1:a]join=inputs=2:channel_layout=stereo[a]",
            "-map", "[a]", "-c:a", "flac", str(original))
        run("ffmpeg", "-v", "error", "-i", str(original), "-af",
            "pan=stereo|c0=c1|c1=c0", "-c:a", "flac", str(reversed_audio))
        approved = self.root / "stereo.json"
        approved.write_text(json.dumps([
            {"audio": original.name, "language": "eng", "default": True}
        ]))
        refs = read_contract(approved)
        self.assertEqual(refs[0][0][:3], (48000, "stereo", 48000))
        self.assertNotEqual(read_candidate(reversed_audio)[0][0], refs[0][0])
        result = receipt(refs, read_candidate(reversed_audio))
        self.assertEqual(result["missing_approved_tracks"], [0])
        self.assertEqual(result["unexpected_candidate_tracks"], [0])

    def test_overlong_cannot_match_prefix(self):
        long = self.root / "long.flac"
        run("ffmpeg", "-v", "error", "-f", "lavfi", "-i",
            "anullsrc=r=8000:cl=mono:d=61", "-c:a", "flac", str(long))
        with self.assertRaises(ValueError):
            read_candidate(long)


if __name__ == "__main__":
    unittest.main()
