import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from subtitle_role_replay import mux, run


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class RealRoleTests(unittest.TestCase):
    def test_delivery_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            video = d / "video.mkv"
            run("ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                "testsrc2=size=160x90:rate=10:duration=1", "-an", "-c:v", "ffv1", str(video))
            sources = [d / "zh.srt", d / "en.srt"]
            for p, word in zip(sources, ("开始", "Begin")):
                p.write_text(f"1\n00:00:00,200 --> 00:00:00,700\n{word}\n\n", encoding="utf-8")
            contract = d / "approved.json"
            rows = [
                {"srt": "zh.srt", "language": "zho", "default": True, "forced": False},
                {"srt": "en.srt", "language": "eng", "default": False, "forced": False},
            ]
            contract.write_text(json.dumps(rows), encoding="utf-8")
            def cli(candidate):
                return subprocess.run([sys.executable, str(Path(__file__).with_name("subtitle_role_receipt.py")),
                                       str(contract), str(candidate)], capture_output=True, text=True)
            cases = [
                ("baseline", [0,1], ["zho","eng"], [1,0], [0,0], 0, []),
                ("reorder", [1,0], ["eng","zho"], [0,1], [0,0], 0, []),
                ("default", [0,1], ["zho","eng"], [0,1], [0,0], 1, ["default","default"]),
                ("language", [0,1], ["eng","zho"], [1,0], [0,0], 1, ["language","language"]),
                ("forced", [0,1], ["zho","eng"], [1,0], [0,1], 1, ["forced"]),
                ("duplicate", [0,0], ["zho","eng"], [1,0], [0,0], 2, []),
            ]
            original = {p: p.read_bytes() for p in [video, *sources, contract]}
            for name, order, labels, defaults, forced, wanted, fields in cases:
                with self.subTest(name=name):
                    out = d / (name+".mkv")
                    mux(video, sources, out, order, labels, defaults, forced)
                    before = out.read_bytes()
                    result = cli(out)
                    self.assertEqual(result.returncode, wanted, result.stderr)
                    report = json.loads(result.stdout)
                    self.assertEqual([f for item in report["metadata_changes"] for f in item["fields"]], fields)
                    if name == "reorder":
                        self.assertEqual(report["matching_candidate_ordinals"], [[1],[0]])
                    if name == "duplicate":
                        self.assertEqual(report["ambiguous_approved_tracks"], [0])
                    self.assertEqual(out.read_bytes(), before)
            result = cli(video)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(json.loads(result.stdout)["missing_approved_tracks"], [0,1])
            self.assertEqual({p: p.read_bytes() for p in original}, original)
            rows[1]["srt"] = rows[0]["srt"]
            contract.write_text(json.dumps(rows), encoding="utf-8")
            self.assertEqual(cli(video).returncode, 2)


if __name__ == "__main__":
    unittest.main()

