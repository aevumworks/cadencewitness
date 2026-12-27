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

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_same_reported_angle_hides_reflection(self):
        help_text = subprocess.check_output(["ffmpeg", "-hide_banner", "-h", "full"], text=True)
        if not all(option in help_text for option in ("-display_rotation", "-display_vflip")):
            self.skipTest("FFmpeg lacks display rotation/reflection input options")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original, rotated, reflected, control = [
                root / (name + ".mp4") for name in ("base", "rotated", "reflected", "control")
            ]

            def ff(*args):
                return subprocess.check_output(
                    ["ffmpeg", "-v", "error", *map(str, args)], timeout=30
                )

            ff("-f", "lavfi", "-i", "testsrc2=size=96x64:rate=4:duration=1",
               "-an", "-c:v", "mpeg4", "-pix_fmt", "yuv420p", original)
            before = original.read_bytes()
            for target, flip in ((rotated, False), (reflected, True), (control, False)):
                overrides = ["-display_rotation", "180"]
                if flip:
                    overrides.append("-display_vflip")
                ff(*overrides, "-i", original, "-map", "0:v:0", "-c", "copy", target)

            def probe(path):
                raw = subprocess.check_output(
                    ["ffprobe", "-v", "error", "-select_streams", "v:0",
                     "-show_entries", "stream=width,height:stream_side_data=rotation,displaymatrix",
                     "-of", "json", str(path)], timeout=30
                )
                return json.loads(raw)["streams"][0]

            a, b = probe(rotated), probe(reflected)
            self.assertEqual((a["width"], a["height"]), (b["width"], b["height"]))
            self.assertEqual((a["width"], a["height"]), (96, 64))
            angles = [next(side["rotation"] for side in stream["side_data_list"]
                           if "displaymatrix" in side) for stream in (a, b)]
            self.assertEqual(angles[0], angles[1])
            self.assertEqual(abs(angles[0]), 180)

            def packets(path):
                raw = subprocess.check_output(
                    ["ffprobe", "-v", "error", "-select_streams", "v:0",
                     "-show_packets", "-show_entries", "packet=data_hash",
                     "-show_data_hash", "sha256", "-of", "json", str(path)], timeout=30
                )
                return [packet["data_hash"] for packet in json.loads(raw)["packets"]]

            self.assertEqual(len(packets(original)), 4)
            self.assertEqual(packets(original), packets(rotated))
            self.assertEqual(packets(rotated), packets(reflected))

            def pixels(path, *, manual=None):
                options = [] if manual is None else ["-noautorotate"]
                filters = [] if manual is None else ["-vf", manual]
                return ff(*options, "-i", path, *filters, "-map", "0:v:0",
                          "-pix_fmt", "yuv420p", "-f", "rawvideo", "-")

            rotated_pixels = pixels(rotated)
            reflected_pixels = pixels(reflected)
            self.assertEqual(len(rotated_pixels), 96 * 64 * 3 // 2 * 4)
            self.assertEqual(rotated_pixels, pixels(original, manual="hflip,vflip"))
            self.assertEqual(reflected_pixels, pixels(original, manual="hflip"))
            self.assertNotEqual(rotated_pixels, reflected_pixels)

            def receipt(left, right):
                proc = subprocess.run(
                    [sys.executable, "-B", "timeline_receipt.py", str(left), str(right),
                     "--require-reported-geometry", "--require-display-matrix"],
                    capture_output=True, text=True, timeout=30
                )
                return proc.returncode, json.loads(proc.stdout)

            code, result = receipt(rotated, reflected)
            self.assertEqual(code, 1)
            self.assertTrue(result["same_reported_geometry"])
            self.assertTrue(result["same_noautorotate_frame_sequence"])
            self.assertTrue(result["same_noautorotate_exact_pts"])
            self.assertTrue(result["same_exact_pts"])
            self.assertFalse(result["same_decoded_frame_sequence"])
            self.assertFalse(result["same_reported_display_matrix"])
            self.assertEqual(result["reference_reported_display_matrix"],
                             [[-65536, 0, 0], [0, -65536, 0], [0, 0, 1073741824]])
            self.assertEqual(result["candidate_reported_display_matrix"],
                             [[-65536, 0, 0], [0, 65536, 0], [0, 0, 1073741824]])
            self.assertEqual(receipt(rotated, control)[0], 0)
            self.assertEqual(original.read_bytes(), before)
