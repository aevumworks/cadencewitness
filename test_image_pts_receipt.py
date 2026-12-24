import unittest
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from image_pts_receipt import compare, inspect


class ImagePTSReceiptTests(unittest.TestCase):
    def test_colliding_packets_with_all_unique_files_present(self):
        r = compare("0 1/10\n0 1/10\n1 1/10\n1 1/10\n1 1/10\n2 1/10\n",
                    {f"frame_{i}.png": True for i in range(3)})
        self.assertFalse(r["matched"])
        self.assertEqual(r["packet_count"], 6)
        self.assertEqual(r["unique_expected_names"], 3)
        self.assertEqual(r["repeated_packet_pts"], [{"pts": 0, "packet_count": 2},
                                                     {"pts": 1, "packet_count": 3}])
        self.assertEqual(r["missing"], [])

    def test_missing_empty_extra_distinguished(self):
        r = compare("0 1/30\n1 1/30\n2 1/30\n",
                    {"frame_0.png": True, "frame_2.png": False, "frame_8.png": True})
        self.assertEqual(r["missing"], ["frame_1.png"])
        self.assertEqual(r["nonregular_or_empty"], ["frame_2.png"])
        self.assertEqual(r["unexpected"], ["frame_8.png"])
        self.assertFalse(r["matched"])

    def test_exact_and_invalid_trace(self):
        self.assertTrue(compare("-1 1/30\r\n0 1/30\r\n",
                                {"frame_-1.png": True, "frame_0.png": True})["matched"])
        for trace in ("", "0 1/30\n\n", "0 0/1", "N/A 1/30", "00 1/30",
                      "0 1/10\n1 1/20"):
            with self.assertRaises(ValueError):
                compare(trace, {})


@unittest.skipUnless(shutil.which("ffmpeg"), "optional FFmpeg unavailable")
class ActualImagePTS(unittest.TestCase):
    def test_real_image2_mux_trace_and_filename_collisions(self):
        help_text = subprocess.run(["ffmpeg", "-hide_banner", "-h", "full"],
                                   capture_output=True, text=True).stdout
        if "-stats_mux_pre" not in help_text:
            self.skipTest("FFmpeg mux statistic option unavailable")
        with TemporaryDirectory() as d:
            root = Path(d)
            source = root / "source.mp4"
            def run(*args):
                return subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "warning", *args],
                                      capture_output=True, text=True, check=True)
            run("-f", "lavfi", "-i", "testsrc2=size=160x90:rate=30:duration=0.2",
                "-an", "-c:v", "mpeg4", "-q:v", "2", "-bf", "0",
                "-video_track_timescale", "90000", str(source))
            for name, base, distinct, matched in (("coarse","1:10",3,False),
                                                   ("exact","1:90000",6,True)):
                directory = root / name
                directory.mkdir()
                trace = root / (name + ".stats")
                run("-i", str(source), "-an", "-fps_mode", "passthrough", "-enc_time_base", base,
                    "-threads", "1", "-stats_mux_pre", str(trace), "-stats_mux_pre_fmt", "{pts} {tb}",
                    "-frame_pts", "1", str(directory / "frame_%d.png"))
                report = inspect(trace, directory)
                self.assertEqual(report["packet_count"], 6)
                self.assertEqual(report["unique_expected_names"], distinct)
                self.assertEqual(report["matched"], matched)
                self.assertEqual(len(list(directory.glob("*.png"))), distinct)


if __name__ == "__main__":
    unittest.main()
