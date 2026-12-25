"""Actual local FFmpeg ASS header-only style change, plus invalid-header controls."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from ass_receipt import compare, parse, read


ASS = """[Script Info]
ScriptType: v4.00+
PlayResX: 160
PlayResY: 90
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,16,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,1,0,{alignment},10,10,10,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.20,0:00:01.20,Default,,0,0,0,,CHECK
"""


class AssReceiptTest(unittest.TestCase):
    def test_header_required(self):
        data = {"streams": [{"codec_name": "ass", "time_base": "1/1000"}],
                "packets": [{"pts": 200, "duration": 1000, "size": 25,
                             "data_hash": "SHA256:" + "1"*64}]}
        with self.assertRaises(ValueError):
            parse(data)
        data["streams"][0]["extradata_hash"] = "SHA256:" + "2"*64
        ref = parse(data)
        data["streams"][0]["extradata_hash"] = "SHA256:" + "3"*64
        result = compare(ref, parse(data))
        self.assertEqual((result["same_header_bytes"], result["same_payload_sequence"],
                          result["same_exact_timing"], result["matched"]),
                         (False, True, True, False))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_placement_header_change_and_render(self):
        filters = subprocess.check_output(["ffmpeg", "-hide_banner", "-filters"],
                                          stderr=subprocess.STDOUT, text=True)
        if " subtitles " not in filters:
            self.skipTest("requires libass subtitles filter")
        with TemporaryDirectory() as td:
            root = Path(td)
            env = dict(os.environ, XDG_CACHE_HOME=str(root / "cache"))
            hashes = {}
            results = {}
            for name, alignment in (("base", 2), ("top", 8)):
                (root / f"{name}.ass").write_text(ASS.format(alignment=alignment), encoding="utf-8")
                subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                                "color=black:size=160x90:rate=10:duration=2",
                                "-i", f"{name}.ass", "-map", "0:v", "-map", "1:s",
                                "-c:v", "ffv1", "-c:s", "ass", f"{name}.mkv"],
                               cwd=root, env=env, check=True, capture_output=True)
                results[name] = read(root / f"{name}.mkv", 0)
                raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", f"{name}.mkv",
                                               "-vf", f"subtitles={name}.mkv", "-an",
                                               "-f", "framemd5", "-"], cwd=root, env=env,
                                              stderr=subprocess.PIPE, text=True)
                hashes[name] = [line for line in raw.splitlines() if line and not line.startswith("#")]
            self.assertTrue(compare(results["base"], results["base"])["matched"])
            out = compare(results["base"], results["top"])
            self.assertEqual((out["same_header_bytes"], out["same_payload_sequence"],
                              out["same_exact_timing"], out["matched"]),
                             (False, True, True, False))
            self.assertEqual(len(hashes["base"]), 20)
            self.assertEqual(len(hashes["top"]), 20)
            self.assertEqual([i for i,(a,b) in enumerate(zip(hashes["base"], hashes["top"])) if a != b],
                             list(range(2,12)))

            repo = Path(__file__).resolve().parent
            original = {name: (root / f"{name}.mkv").read_bytes() for name in ("base", "top")}
            for candidate, status in (("base", 0), ("top", 1), ("missing", 2)):
                with self.subTest(cli=candidate):
                    run = subprocess.run([sys.executable, str(repo / "ass_receipt.py"),
                                          str(root / "base.mkv"), str(root / f"{candidate}.mkv")],
                                         capture_output=True)
                    self.assertEqual(run.returncode, status, run.stderr)
                    if status != 2:
                        self.assertEqual(json.loads(run.stdout)["matched"], status == 0)
            self.assertEqual(original, {name: (root / f"{name}.mkv").read_bytes() for name in original})
