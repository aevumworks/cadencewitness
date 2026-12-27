import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent


class HDRQuickstartTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                         "native FFmpeg required")
    def test_native_cli_demo(self):
        encoders = subprocess.check_output(["ffmpeg", "-hide_banner", "-encoders"])
        if b"libx265" not in encoders:
            self.skipTest("native libx265 required")
        result = subprocess.run(
            [sys.executable, "-S", "-B", str(ROOT / "try_hdr_delivery.py")],
            capture_output=True, timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertTrue(report["same_decoded_yuv"])
        self.assertTrue(report["original_removed_from_review_path"])
        self.assertEqual([case["exit"] for case in report["cases"]], [0, 1, 2])
        self.assertEqual(report["cases"][-1]["matches"], ["complete"])
        self.assertEqual(report["cases"][-1]["differs"], ["changed"])
        self.assertEqual(report["cases"][-1]["unverified"], ["missing-video", "missing-contract"])
