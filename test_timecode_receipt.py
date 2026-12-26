import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from timecode_receipt import compare, observation, read


class TimecodeTests(unittest.TestCase):
    def test_unavailable_not_equal(self):
        without = observation({"streams": [{"codec_type": "video"}]})
        self.assertEqual(compare(without, without)["status"], "unavailable")
        with self.assertRaises(ValueError):
            observation({"streams": [{"codec_type": "video"}, {"codec_type": "video"}]})
        video = {"codec_type": "video", "avg_frame_rate": "30000/1001",
                 "tags": {"timecode": "00:09:59;29"}}
        track = {**video, "codec_type": "data", "codec_tag_string": "tmcd"}
        known = observation({"streams": [video, track]})
        self.assertEqual(compare(known, known)["status"], "same")
        ambiguous = observation({"streams": [video, track, track]})
        self.assertEqual(compare(known, ambiguous)["status"], "unavailable")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                         "requires FFmpeg and ffprobe")
    def test_native_remux_timecode_without_video_packet_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reference = root / "reference.mov"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "testsrc2=size=64x64:rate=30000/1001:duration=0.4",
                            "-c:v", "mpeg4", "-q:v", "2", "-timecode",
                            "01:00:00;00", str(reference)], check=True, timeout=30)
            def digests(path):
                out = []
                for option in (["-c", "copy"], []):
                    data = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(path),
                        "-map", "0:v:0", *option, "-f", "hash", "-"], timeout=30)
                    out.append(data)
                stamp = subprocess.check_output(["ffprobe", "-v", "error",
                    "-select_streams", "v:0", "-show_entries", "packet=pts,dts,duration",
                    "-of", "json", str(path)], timeout=30)
                return out, json.loads(stamp)
            original = digests(reference)
            self.assertEqual(read(reference)["tmcd_timecode"], "01:00:00;00")
            for name, code, wanted in (("same", "01:00:00;00", 0),
                                       ("shifted", "01:00:01;00", 1),
                                       ("non-drop", "01:00:00:00", 1),
                                       ("missing", None, 1)):
                target = root / (name + ".mov")
                options = ["-timecode", code] if code else ["-write_tmcd", "0"]
                subprocess.run(["ffmpeg", "-v", "error", "-i", str(reference),
                    "-map", "0:v:0", "-map_metadata", "-1", "-c", "copy",
                    *options, str(target)], check=True, timeout=30)
                self.assertEqual(digests(target), original)
                result = subprocess.run([sys.executable, str(Path(__file__).with_name(
                    "timecode_receipt.py")), str(reference), str(target)],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, wanted, result.stderr)
                row = json.loads(result.stdout)
                self.assertEqual(row["delivered"]["tmcd_timecode"], code)
                self.assertEqual(row["delivered"]["video_timecode"], code)
                self.assertEqual(row["delivered"]["tmcd_count"], int(code is not None))
                self.assertEqual(row["status"], "different" if wanted else "same")
