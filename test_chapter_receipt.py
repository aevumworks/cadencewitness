import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from chapter_receipt import compare, inventory, probe

ROOT = Path(__file__).resolve().parent


class ChapterReceiptTests(unittest.TestCase):
    def test_exact_rational_and_missing_title(self):
        def chapter(base, start, end, **tags):
            return inventory({"chapters": [{"time_base": base, "start": start,
                                             "end": end, "tags": tags}]})
        a = chapter("1/1000", 500, 2000, title="章节")
        self.assertTrue(compare(a, chapter("1/90000", 45000, 180000, title="章节"))["matches"])
        self.assertFalse(compare(a, chapter("1/90000", 45001, 180000, title="章节"))["matches"])
        self.assertFalse(compare(chapter("1/1000", 0, 1000),
                                 chapter("1/1000", 0, 1000, title=""))["matches"])
        self.assertEqual(compare(a, [])["differences"][0]["fields"], ["missing"])
        self.assertEqual(compare(a, a+a)["differences"][0]["fields"], ["extra"])
        for bad in ({}, {"chapters": [{}]}, {"chapters": [{"time_base": "1/0", "start": 0, "end": 1}]},
                    {"chapters": [{"time_base": "1/1000", "start": 2, "end": 1}]},
                    {"chapters": [{"time_base": "1/1000", "start": True, "end": 1}]}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                inventory(bad)
        with self.assertRaises(ValueError):
            compare([], [])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                         "requires FFmpeg and ffprobe")
    def test_actual_remux_chapter_loss_title_and_time_change(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            def run(*args):
                subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)],
                               check=True, timeout=30)
            raw = root / "raw.mkv"
            run("-f", "lavfi", "-i", "testsrc2=size=64x64:rate=10:duration=6",
                "-an", "-c:v", "ffv1", raw)
            expected = [(0, 2000, "开场"), (2000, 4000, "实验"), (4000, 6000, "结果")]
            def metadata(name, chapters):
                f = root / (name + ".txt")
                f.write_text(";FFMETADATA1\n" + "".join(
                    f"[CHAPTER]\nTIMEBASE=1/1000\nSTART={a}\nEND={b}\ntitle={t}\n"
                    for a, b, t in chapters), encoding="utf-8")
                return f
            base = root / "base.mkv"
            run("-i", raw, "-i", metadata("reference", expected),
                "-map", "0:v:0", "-map_chapters", "1", "-c", "copy", base)
            variants = {"control": None, "lost": [],
                        "title": [(0, 2000, "开场"), (2000, 4000, "误标"), (4000, 6000, "结果")],
                        "shift": [(0, 2500, "开场"), (2500, 4000, "实验"), (4000, 6000, "结果")]}
            original = probe(base)
            self.assertEqual(original, [{"start": str(a//1000), "end": str(b//1000), "title": t}
                                        for a, b, t in expected])
            expected_fields = {"control": [], "lost": [["missing"]]*3,
                               "title": [["title"]], "shift": [["end"], ["start"]]}
            def digest(path, mode):
                suffix = ["-c", "copy", "-f", "hash", "-"] if mode == "packet" else [
                    "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"]
                return hashlib.sha256(subprocess.check_output(
                    ["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0", *suffix],
                    timeout=30)).hexdigest()
            controls = {mode: digest(base, mode) for mode in ("packet", "pixels")}
            for name, chapters in variants.items():
                with self.subTest(name=name):
                    out = root / (name + ".mkv")
                    if chapters is None:
                        run("-i", base, "-map", "0:v:0", "-c", "copy", out)
                    elif not chapters:
                        run("-i", base, "-map", "0:v:0", "-map_chapters", "-1", "-c", "copy", out)
                    else:
                        run("-i", base, "-i", metadata(name, chapters), "-map", "0:v:0",
                            "-map_chapters", "1", "-c", "copy", out)
                    for mode in controls:
                        self.assertEqual(digest(out, mode), controls[mode])
                    result = compare(original, probe(out))
                    self.assertEqual([x["fields"] for x in result["differences"]], expected_fields[name])
                    cli = subprocess.run([sys.executable, str(ROOT / "chapter_receipt.py"),
                                          str(base), str(out)], capture_output=True, text=True)
                    self.assertEqual(cli.returncode, int(name != "control"))
                    self.assertEqual(json.loads(cli.stdout), result)
