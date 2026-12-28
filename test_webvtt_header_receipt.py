import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from webvtt_header_receipt import declarations, review

VTT = """WEBVTT

STYLE
::cue { color: lime; background-color: black; }
::cue(.warning) { color: red; }

REGION
id:fred
width:40%
lines:3
regionanchor:0%,100%
viewportanchor:10%,90%

alpha
00:00:00.000 --> 00:00:01.000 region:fred
<c.warning>Hello world</c>

beta
00:00:01.000 --> 00:00:02.000 line:90% position:80% align:end
Second line
"""


class HeaderTests(unittest.TestCase):
    def test_literal_blocks_and_refusals(self):
        original = declarations(VTT.encode())
        self.assertEqual([row[0] for row in original], ["STYLE", "REGION"])
        self.assertEqual(declarations(b"\xef\xbb\xbf" + VTT.replace("\n", "\r\n").encode()), original)
        self.assertEqual(declarations(VTT.replace("STYLE\n", "NOTE example\nignore this\n\nSTYLE\n").encode()), original)
        self.assertNotEqual(declarations(VTT.replace("color: lime", "color: blue").encode()), original)
        self.assertNotEqual(declarations(VTT.replace("width:40%", "width:50%").encode()), original)
        self.assertNotEqual(declarations(VTT.replace("STYLE\n", "STYLE\n::cue { opacity: .5; }\n\nSTYLE\n").encode()), original)
        for invalid in (VTT.replace("WEBVTT", "WEBVTT\nRegion: id=fred"),
                        VTT + "\nSTYLE\n::cue { color: red; }\n",
                        VTT.replace("STYLE\n::cue", "UNKNOWN\n::cue"),
                        VTT.replace("width:40%", "width:\x0040%"),
                        "WEBVTT\n\nSTYLE\n::cue {}\n", VTT.replace("STYLE\n", "STYLE\n\n")):
            with self.subTest(invalid=invalid[:40]), self.assertRaises(ValueError):
                declarations(invalid.encode())

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "native tools optional")
    def test_native_copy_preserves_cues_but_drops_declarations(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "source.vtt"
            source.write_bytes(VTT.encode())
            copied = root / "copy.vtt"
            subprocess.run(["ffmpeg", "-v", "error", "-i", str(source), "-c:s", "copy", str(copied)],
                           check=True, capture_output=True, timeout=20)
            color = root / "color.vtt"
            color.write_bytes(VTT.replace("color: lime", "color: blue").encode())
            width = root / "width.vtt"
            width.write_bytes(VTT.replace("width:40%", "width:50%").encode())
            for candidate, code, count in ((source, 0, 2), (copied, 1, 0), (color, 1, 2), (width, 1, 2)):
                report = review(source, candidate)
                self.assertTrue(report["cue_receipt"]["matched"])
                self.assertEqual(sum(report["delivered_declarations"].values()), count)
                self.assertEqual(report["matched"], code == 0)
                cli = subprocess.run([sys.executable, "-S", "-B", str(Path(__file__).with_name("webvtt_header_receipt.py")),
                                      str(source), str(candidate)], capture_output=True, text=True, timeout=30)
                self.assertEqual(cli.returncode, code, cli.stderr)
                self.assertEqual(json.loads(cli.stdout), report)
            self.assertEqual(source.read_bytes(), VTT.encode())
