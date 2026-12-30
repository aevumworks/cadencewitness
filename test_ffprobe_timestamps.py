from fractions import Fraction as F
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import sys
import unittest

from ffprobe_timestamps import probe, timestamps


class ParserTests(unittest.TestCase):
    def sample(self):
        return {"streams": [{"index": 2, "time_base": "1/30000"}],
                "frames": [{"stream_index": 2, "pts": n, "pts_time": "0"}
                           for n in (-1001, 0, 1001, 1001)]}

    def test_exact_signed_and_duplicate_pts(self):
        self.assertEqual(timestamps(self.sample()), [F(-1001,30), F(0), F(1001,30), F(1001,30)])

    def test_positive_scale_integer_order_and_exact_millisecond_oracle(self):
        # Large signed integers, duplicate timestamps, textual PTS, and
        # non-unit time-base numerators must remain exact without float.
        points = [-10**22, -1001, -1, 0, 0, 1, 1001, 10**22]
        for numerator in (1, 2, 1001, 123456789):
            for denominator in (1, 3, 1000, 30000, 90001, 10**18 + 3):
                for index in (0, 12):
                    with self.subTest(n=numerator, d=denominator, stream=index):
                        data = {"streams": [{"index": str(index),
                                             "time_base": f"{numerator}/{denominator}"}],
                                "frames": [{"stream_index": index,
                                            "pts": str(p) if i % 2 else p}
                                           for i, p in enumerate(points)]}
                        expected = [F(p * numerator * 1000, denominator) for p in points]
                        self.assertEqual(timestamps(data), expected)
                        data["frames"][-1]["pts"] = -1
                        with self.assertRaisesRegex(ValueError, "decreasing PTS at frame 7"):
                            timestamps(data)

    def test_bad_timebase_or_multiple_streams(self):
        for bad in ("0/1", "1/0", "N/A", "0.1", None):
            d = self.sample()
            d["streams"][0]["time_base"] = bad
            with self.subTest(bad=bad), self.assertRaises((ValueError, ZeroDivisionError)):
                timestamps(d)
        d = self.sample(); d["streams"].append(d["streams"][0])
        with self.assertRaises(ValueError):
            timestamps(d)

    def test_invalid_missing_and_decreasing_pts(self):
        for bad in (None, "N/A", "1.2", True, float(1), -1002):
            d = self.sample()
            d["frames"][1]["pts"] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                timestamps(d)

    def test_no_frames_and_mixed_streams(self):
        d = self.sample(); d["frames"] = []
        with self.assertRaises(ValueError):
            timestamps(d)
        d = self.sample(); d["frames"][0]["stream_index"] = 3
        with self.assertRaises(ValueError):
            timestamps(d)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg tools not installed")
class ActualVideoTests(unittest.TestCase):
    def test_reordered_packets_do_not_define_frame_cadence(self):
        with tempfile.TemporaryDirectory() as d:
            video = Path(d) / "b-frames.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "testsrc2=size=64x64:rate=30:duration=0.4", "-an",
                            "-c:v", "mpeg4", "-bf", "2", "-g", "12",
                            "-video_track_timescale", "30000", str(video)],
                           check=True, capture_output=True)
            packets = json.loads(subprocess.check_output([
                "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_packets",
                "-show_entries", "stream=time_base:packet=pts,dts", "-of", "json", str(video)
            ]))
            scale = F(packets["streams"][0]["time_base"]) * 1000
            pts = [int(p["pts"]) * scale for p in packets["packets"]]
            dts = [int(p["dts"]) * scale for p in packets["packets"]]
            self.assertEqual(len(pts), 12)
            self.assertTrue(any(b < a for a, b in zip(pts, pts[1:])))
            self.assertTrue(all(b - a == F(100, 3) for a, b in zip(dts, dts[1:])))
            # The actual decoder reports the regular presentation grid.
            # Equality to sorted packet PTS is specific to this fixture.
            self.assertEqual(probe(video), [F(i * 100, 3) for i in range(12)])
            self.assertEqual(sorted(pts), probe(video))

    def test_exact_and_remuxed_and_deliberately_sparse(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            exact, remux, sparse = (root / n for n in ("exact.mp4", "remux.mkv", "sparse.mp4"))
            # Silent, small synthetic frames; use built-in MPEG-4 encoder.
            common = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                      "color=c=black:s=64x64:r=30000/1001:d=0.4", "-an"]
            enc = ["-c:v", "mpeg4", "-video_track_timescale", "30000"]
            subprocess.run(common + enc + [str(exact)], check=True, capture_output=True)
            subprocess.run(["ffmpeg","-v","error","-i",str(exact),"-map","0:v:0","-an","-c","copy",str(remux)],check=True,capture_output=True)
            subprocess.run(common + ["-vf", "select=not(eq(n\\,3))", "-fps_mode", "passthrough"] + enc + [str(sparse)],check=True,capture_output=True)
            t = probe(exact)
            cli = subprocess.run([sys.executable, str(Path(__file__).with_name("ffprobe_timestamps.py")), str(exact)], check=True, capture_output=True, text=True)
            self.assertEqual([F(v) for v in cli.stdout.splitlines()], t)
            step = F(1001,30)
            self.assertEqual(len(t),12)
            self.assertTrue(all(b-a == step for a,b in zip(t,t[1:])))
            r = probe(remux)
            self.assertEqual(len(r),len(t))
            self.assertTrue(all(abs(x-y) <= F(1,2) for x,y in zip(r,t)))
            s = probe(sparse)
            self.assertEqual(len(s),len(t)-1)
            self.assertEqual([b-a for a,b in zip(s,s[1:])].count(2*step),1)
            self.assertEqual([x for i,x in enumerate(t) if i != 3],s)


if __name__ == "__main__":
    unittest.main()
