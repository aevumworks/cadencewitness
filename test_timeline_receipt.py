from fractions import Fraction
import unittest
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile

from timeline_receipt import compare, require_duration, stream_duration


class TimelineReceiptTests(unittest.TestCase):
    def test_middle_segment_shift_with_matching_endpoints(self):
        p = [Fraction(i * 100, 3) for i in range(180)]
        q = [x + (Fraction(50, 3) if 60 <= i < 120 else 0) for i, x in enumerate(p)]
        keys = [(1, str(i)) for i in range(180)]
        self.assertEqual(p[0], q[0])
        self.assertEqual(p[-1], q[-1])
        r = compare((p, keys), (q, keys))
        self.assertTrue(r["same_decoded_frame_sequence"])
        self.assertFalse(r["matched"])
        self.assertEqual(r["shifted_frames"], 60)
        self.assertEqual(r["offset_runs"], [
            {"first_frame": 60, "last_frame": 119, "frames": 60,
             "candidate_minus_reference_ms": "50/3"}
        ])

    def test_exact_match(self):
        item = ([Fraction(0), Fraction(100, 3)], [(1, "a"), (1, "b")])
        r = compare(item, item)
        self.assertTrue(r["matched"])
        self.assertEqual(r["shifted_frames"], 0)

    def test_refuse_content_alignment_after_reorder_or_deletion(self):
        p = [Fraction(0), Fraction(1)]
        keys = [(1, "a"), (1, "b")]
        for q, other in ((p, keys[::-1]), (p[:1], keys[:1])):
            r = compare((p, keys), (q, other))
            self.assertFalse(r["same_decoded_frame_sequence"])
            self.assertIsNone(r["offset_runs"])

    def test_split_offset_runs_and_negative(self):
        p = [Fraction(i) for i in range(5)]
        q = [Fraction(0), Fraction(1, 2), Fraction(2), Fraction(5, 2), Fraction(4)]
        keys = [(1, "a")] * 5
        self.assertEqual(compare((p, keys), (q, keys))["offset_runs"], [
            {"first_frame": 1, "last_frame": 1, "frames": 1,
             "candidate_minus_reference_ms": "-1/2"},
            {"first_frame": 3, "last_frame": 3, "frames": 1,
             "candidate_minus_reference_ms": "-1/2"},
        ])

    def test_mismatch_between_input_hash_and_pts_count(self):
        with self.assertRaises(ValueError):
            compare(([Fraction(0)], []), ([Fraction(0)], [(1, "a")]))


    def test_stream_duration_exact_units_and_missing_evidence(self):
        self.assertEqual(stream_duration({"streams":[{"time_base":"1/30000",
                                                      "duration_ts":60000}]}), Fraction(2000))
        self.assertEqual(stream_duration({"streams":[{"time_base":"1/90000",
                                                      "duration_ts":"180000"}]}), Fraction(2000))
        for bad in (None, "N/A", 0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                stream_duration({"streams":[{"time_base":"1/30000","duration_ts":bad}]})

    def test_duration_difference_is_independent_of_pts_and_content(self):
        item = ([Fraction(0)], [(1, "a")])
        prior = compare(item, item)
        result = require_duration(prior, Fraction(100, 3), Fraction(200, 3))
        self.assertTrue(prior["matched"])
        self.assertFalse(result["matched"])
        self.assertTrue(result["same_exact_pts"])
        self.assertTrue(result["same_decoded_frame_sequence"])
        self.assertEqual(result["candidate_stream_duration_ms"], "200/3")


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg tools not installed")
class ActualDurationTests(unittest.TestCase):
    def test_same_decoded_frames_and_pts_different_stream_duration(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            before, after = root / "reference.mp4", root / "long.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",
                            "testsrc2=size=64x64:rate=30:duration=0.4","-an",
                            "-c:v","mpeg4","-bf","0","-video_track_timescale","30000",str(before)],
                           check=True,capture_output=True)
            subprocess.run(["ffmpeg","-v","error","-i",str(before),"-c","copy",
                            "-bsf:v",r"setts=duration=if(eq(N\,11)\,16000\,DURATION)",
                            str(after)],check=True,capture_output=True)
            cli = [sys.executable,str(Path(__file__).with_name("timeline_receipt.py"))]
            baseline = subprocess.run(cli+[str(before),str(after)], check=True,
                                      capture_output=True,text=True)
            self.assertTrue(json.loads(baseline.stdout)["matched"])
            strict = subprocess.run(cli+["--require-stream-duration",str(before),str(after)],
                                    capture_output=True,text=True)
            self.assertEqual(strict.returncode,1,strict.stderr)
            result=json.loads(strict.stdout)
            self.assertEqual(result["reference_stream_duration_ms"],"400")
            self.assertEqual(result["candidate_stream_duration_ms"],"900")
            self.assertTrue(result["same_exact_pts"])
            self.assertTrue(result["same_decoded_frame_sequence"])
            self.assertFalse(result["matched"])
