import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from timeline_receipt import stream_display_matrix


class DisplayMatrixTests(unittest.TestCase):
    def test_absent_and_malformed_matrix(self):
        self.assertIsNone(stream_display_matrix({"streams": [{}]}))
        with self.assertRaises(ValueError):
            stream_display_matrix({"streams": [{"side_data_list": [{"side_data_type": "Display Matrix",
                                                                   "displaymatrix": "bad"}]}]})

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_rotation_declarations_change_autorotated_frames_not_stored_frames(self):
        help_text = subprocess.check_output(["ffmpeg", "-hide_banner", "-h", "full"], text=True)
        if "-display_rotation" not in help_text:
            self.skipTest("FFmpeg lacks display_rotation input option")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original, old, new, control = [root / (name + ".mp4") for name in ("base", "old", "new", "control")]
            def ff(*args):
                subprocess.run(["ffmpeg", "-v", "error", *map(str, args)], check=True, timeout=30)
            ff("-f", "lavfi", "-i", "testsrc2=size=96x64:rate=4:duration=1",
               "-an", "-c:v", "mpeg4", "-pix_fmt", "yuv420p", original)
            for target, angle in ((old, 90), (new, 180), (control, 90)):
                ff("-display_rotation", angle, "-i", original, "-map", "0:v:0", "-c", "copy", target)
            def receipt(a, b):
                proc = subprocess.run([sys.executable, "timeline_receipt.py", str(a), str(b),
                                       "--require-reported-geometry", "--require-display-matrix"],
                                      capture_output=True, text=True, timeout=30)
                return proc.returncode, json.loads(proc.stdout)
            code, result = receipt(old, new)
            self.assertEqual(code, 1)
            self.assertTrue(result["same_reported_geometry"])
            self.assertTrue(result["same_noautorotate_frame_sequence"])
            self.assertTrue(result["same_noautorotate_exact_pts"])
            self.assertFalse(result["same_decoded_frame_sequence"])
            self.assertFalse(result["same_reported_display_matrix"])
            self.assertEqual(receipt(old, control)[0], 0)
            code, result = receipt(original, original)
            self.assertEqual(code, 0)
            self.assertIsNone(result["reference_reported_display_matrix"])
