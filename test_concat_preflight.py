import collections
from fractions import Fraction
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from concat_preflight import compare, inspect, signature
from ffprobe_timestamps import probe


def fixture(base):
    return {"streams": [{"codec_type": "video", "codec_name": "h264", "width": 160,
                         "height": 90, "pix_fmt": "yuv420p", "time_base": base}]}


class ConcatPreflightTests(unittest.TestCase):
    def test_time_base_rational_and_mismatch(self):
        a = signature(fixture("1/90000"))
        self.assertEqual(compare([a, signature(fixture("2/180000"))]), [])
        b = signature(fixture("1/30000"))
        self.assertEqual(compare([a,b]), [{"input_index": 1, "field": "time_base",
                                           "reference": "1/90000", "actual": "1/30000"}])

    def test_multi_stream_or_missing_metadata_rejected(self):
        data = fixture("1/30000")
        data["streams"].append({"codec_type": "audio"})
        with self.assertRaises(ValueError):
            signature(data)
        data = fixture("1/30000")
        del data["streams"][0]["time_base"]
        with self.assertRaises(ValueError):
            signature(data)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
class RealConcatTimebaseTests(unittest.TestCase):
    def test_stream_copy_can_keep_content_and_corrupt_timing(self):
        codecs = subprocess.check_output(["ffmpeg", "-hide_banner", "-encoders"], text=True)
        if "libx264 " not in codecs:
            self.skipTest("requires libx264 encoder")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, timescale, filters in (("a", "90000", []), ("b", "30000", ["-vf", "hflip"])):
                subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                                "testsrc2=size=160x90:rate=30:duration=2", *filters,
                                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-bf", "0",
                                "-g", "30", "-threads", "1", "-video_track_timescale", timescale,
                                str(root/(name+".mp4"))], check=True)
            a,b,normal = (root/(n+".mp4") for n in ("a","b","b90"))
            self.assertEqual([m["field"] for m in compare([inspect(a),inspect(b)])], ["time_base"])
            subprocess.run(["ffmpeg","-v","error","-i",str(b),"-map","0:v:0","-c","copy",
                            "-video_track_timescale","90000",str(normal)], check=True)
            self.assertEqual(compare([inspect(a),inspect(normal)]), [])
            def hashes(path):
                data = subprocess.check_output(["ffmpeg","-v","error","-copyts","-i",str(path),
                            "-map","0:v:0","-fps_mode","passthrough","-enc_time_base","demux",
                            "-f","framehash","-hash","sha256","-"], text=True)
                return [row.split(",")[-1].strip() for row in data.splitlines()
                        if row and not row.startswith("#")]
            expected = hashes(a) + hashes(b)
            for label, second, gap, count in (("mixed",b,Fraction(1,90),60),
                                               ("matching",normal,Fraction(100,3),119)):
                listing = root/(label+".txt")
                listing.write_text(f"file 'a.mp4'\nfile '{second.name}'\n")
                dest = root/(label+".mp4")
                subprocess.run(["ffmpeg","-v","error","-f","concat","-safe","1","-i",str(listing),
                                "-map","0:v:0","-c","copy",str(dest)], check=True)
                self.assertEqual(hashes(dest),expected)
                pts = probe(dest)
                self.assertEqual(len(pts),120)
                gaps = collections.Counter(y-x for x,y in zip(pts,pts[1:]))
                self.assertEqual(gaps[gap], count)
