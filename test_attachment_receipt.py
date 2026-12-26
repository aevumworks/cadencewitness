import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from attachment_receipt import inventory, compare, probe


class AttachmentTests(unittest.TestCase):
    def test_ambiguous_or_unavailable_evidence(self):
        row = {"tags": {"filename": "a.txt", "mimetype": "text/plain"},
               "extradata_size": 1, "extradata_hash": "SHA256:" + "a"*64}
        payload = {"format": {"format_name": "matroska,webm"}, "streams": [row]}
        self.assertEqual(inventory(payload)["a.txt"]["sha256"], "a"*64)
        for rows in ([row, row], [{**row, "extradata_hash": "unknown"}],
                     [{**row, "extradata_size": True}]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                inventory({**payload, "streams": rows})
        self.assertEqual(inventory({**payload, "streams": []}), {})
        self.assertTrue(compare(inventory(payload), inventory(payload))["matches"])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_native_stream_copy_attachment_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a, b = root/"a.txt", root/"b.txt"
            a.write_bytes(b"approved A")
            b.write_bytes(b"modified B")
            base = root/"base.mkv"

            def ff(*args):
                return subprocess.check_output(["ffmpeg", "-v", "error", *map(str, args)], timeout=30)

            def make(name, attach=None, filename="readme.txt", mime="text/plain"):
                target = root/(name+".mkv")
                opt = [] if attach is None else ["-attach", attach, "-metadata:s:t:0",
                      "filename="+filename, "-metadata:s:t:0", "mimetype="+mime]
                ff("-i", base, "-map", "0:v", "-c", "copy", *opt, target)
                return target

            ff("-f", "lavfi", "-i", "testsrc2=size=64x64:rate=2:duration=1",
               "-c:v", "ffv1", base)
            ref = make("reference", a)
            approved = probe(ref)
            self.assertEqual(approved["readme.txt"]["sha256"], hashlib.sha256(a.read_bytes()).hexdigest())
            cases = [(make("control", a), 0, []),
                     (make("changed", b), 1, ["sha256"]),
                     (make("mime", a, mime="application/octet-stream"), 1, ["mimetype"]),
                     (make("renamed", a, filename="renamed.txt"), 1, []),
                     (make("missing"), 1, [])]
            pixels = ff("-i", ref, "-map", "0:v:0", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-")
            for target, code, fields in cases:
                with self.subTest(target=target):
                    self.assertEqual(ff("-i", target, "-map", "0:v:0", "-f", "rawvideo",
                                        "-pix_fmt", "yuv420p", "-"), pixels)
                    proc = subprocess.run([sys.executable, "attachment_receipt.py", ref, target],
                                          capture_output=True, text=True, timeout=30)
                    self.assertEqual(proc.returncode, code, proc.stderr)
                    report = json.loads(proc.stdout)
                    self.assertEqual([f for item in report["changed"] for f in item["fields"]], fields)
                    if target.stem in ("missing", "renamed"):
                        self.assertEqual(report["missing"], ["readme.txt"])
                    if target.stem == "renamed":
                        self.assertEqual(report["unexpected"], ["renamed.txt"])
            self.assertEqual(subprocess.run([sys.executable, "attachment_receipt.py", base, base],
                             capture_output=True, timeout=30).returncode, 2)


if __name__ == "__main__":
    unittest.main()
