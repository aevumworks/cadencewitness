import shutil
import subprocess
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from ffprobe_timestamps import probe
from frame_repeats import inspect, parse_framehash, report, report_framehash_stream


class RepeatTests(unittest.TestCase):
    def test_exact_rational_grid_and_runs(self):
        points, keys = parse_framehash("#hash: SHA256\n#tb 0: 1/30000\n" +
            "\n".join(f"0,{pts},{pts},1001,100,{digest*64}" for pts, digest in
                      [(0, "a"), (1001, "a"), (2002, "b"), (3003, "a")]))
        result = report(points, points, keys)
        self.assertEqual(result["equal_adjacent_pairs"], 1)
        self.assertEqual(result["identical_decoded_runs"], [{
            "first_frame": 0, "last_frame": 1, "frames": 2,
            "start_ms": "0", "end_ms": "1001/30", "pts_span_ms": "1001/30",
        }])

    def test_reject_shifted_grid_and_count_mismatch(self):
        with self.assertRaises(ValueError):
            report([Fraction(0), Fraction(1)], [Fraction(1), Fraction(2)], [(1,"a")]*2)
        with self.assertRaises(ValueError):
            report([Fraction(0)], [Fraction(0)], [])

    def test_reject_wrong_hash_and_time_base(self):
        for payload in ("#hash: MD5\n#tb 0: 1/30\n",
                        "#hash: SHA256\n#tb 0: 1/0\n",
                        "#hash: SHA256\n#tb 0: 1/30\n0,0,0,1,10,bad"):
            with self.subTest(payload=payload):
                with self.assertRaises((ValueError, ZeroDivisionError)):
                    parse_framehash(payload)

    def test_streamed_receipt_matches_materialized_grid_and_runs(self):
        import io,random
        rng=random.Random(462)
        for n in (1,2,3,31,1000):
            for scale in ("1/30","1/30000","1001/30000"):
                pts=[(i//2-17)*1001 for i in range(n)]
                hashes=[rng.choice("abc") for _ in range(n)]
                sizes=[rng.choice((100,101)) for _ in range(n)]
                rows=[f"0,{p},{p},1,{size},{h*64}" for p,size,h in zip(pts,sizes,hashes)]
                raw=f"#hash: SHA256\n#tb 0: {scale}\n"+"\n".join(rows)+"\n"
                times,keys=parse_framehash(raw)
                wanted=report(times,times,keys)
                self.assertEqual(report_framehash_stream(times,io.StringIO(raw)),wanted)
                for bad in (raw+rows[-1]+"\n",raw.replace(rows[-1]+"\n",""),
                            raw+"#tb 0: 1/30\n",raw+"0,0,0,1,1,bad\n"):
                    with self.assertRaises(ValueError):
                        report_framehash_stream(times,io.StringIO(bad))
                wrong=list(times);wrong[-1]+=1
                with self.assertRaises(ValueError):
                    report_framehash_stream(wrong,io.StringIO(raw))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
class RepeatIntegrationTests(unittest.TestCase):
    def test_same_pts_different_decoded_content(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name, duration, filters in (
                ("motion", 3, []),
                ("hold", 2, ["-vf", "tpad=stop_mode=clone:stop_duration=1"]),
                ("variable", 2, ["-vf", "select='not(mod(n,3))+eq(mod(n,5),1)'",
                                  "-fps_mode", "vfr"]),
            ):
                path = root / (name + ".mkv")
                subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                                f"testsrc2=size=160x90:rate=30:duration={duration}",
                                *filters, "-c:v", "ffv1", "-threads", "1", str(path)],
                               check=True)
            motion, hold, variable = (root / (n + ".mkv") for n in ("motion", "hold", "variable"))
            self.assertEqual(probe(motion), probe(hold))
            self.assertEqual(inspect(motion)["equal_adjacent_pairs"], 0)
            result = inspect(hold)
            self.assertEqual(result["frames"], 90)
            self.assertEqual(result["equal_adjacent_pairs"], 30)
            self.assertEqual(result["identical_decoded_runs"][0]["pts_span_ms"], "1000")
            self.assertEqual(inspect(variable)["frames"], 28)
            self.assertEqual(inspect(variable)["equal_adjacent_pairs"], 0)
