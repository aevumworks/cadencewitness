import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from color_metadata_receipt import compare, probe


class ColorMetadataTests(unittest.TestCase):
    def test_unknown_is_not_a_match(self):
        self.assertFalse(compare({}, {}, ["color_range"])["matches"])
        self.assertEqual(compare({"color_range": "unknown"}, {"color_range": "unknown"},
                                 ["color_range"])["fields"][0]["state"], "unknown")
        with self.assertRaises(ValueError):
            compare({}, {}, ["color_range", "color_range"])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                         "requires FFmpeg and ffprobe")
    def test_remux_color_range_changes_rgb_conversion_not_yuv_samples(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old, changed, control = [root / name for name in ("old.mkv", "changed.mkv", "control.mkv")]
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "testsrc2=size=64x64:rate=4:duration=1", "-an", "-c:v", "ffv1",
                            "-pix_fmt", "yuv420p", "-color_range", "tv",
                            "-colorspace", "bt709", str(old)], check=True, timeout=30)
            for target, color in ((changed, "pc"), (control, "tv")):
                subprocess.run(["ffmpeg", "-v", "error", "-i", str(old), "-map", "0:v:0",
                                "-c", "copy", "-color_range", color, str(target)],
                               check=True, timeout=30)
            def digest(path, mode):
                suffix = ["-c", "copy", "-f", "hash", "-"] if mode == "packet" else [
                    "-an", "-f", "rawvideo", "-pix_fmt", mode, "-"]
                return hashlib.sha256(subprocess.check_output(
                    ["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0", *suffix],
                    timeout=30)).hexdigest()
            fields = ["color_range", "color_space"]
            self.assertTrue(compare(probe(old), probe(control), fields)["matches"])
            result = compare(probe(old), probe(changed), fields)
            self.assertEqual([row["state"] for row in result["fields"]], ["difference", "match"])
            for mode in ("packet", "yuv420p", "rgb24"):
                self.assertEqual(digest(old, mode), digest(control, mode))
            self.assertEqual(digest(old, "packet"), digest(changed, "packet"))
            self.assertEqual(digest(old, "yuv420p"), digest(changed, "yuv420p"))
            self.assertNotEqual(digest(old, "rgb24"), digest(changed, "rgb24"))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"requires FFmpeg and ffprobe")
    def test_remux_chroma_location_changes_declaration_not_native_samples(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);base=root/"base.mkv";a=root/"reference.mkv";b=root/"left.mkv";c=root/"center.mkv"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=64x64:rate=4:duration=1",
                "-an","-c:v","ffv1","-pix_fmt","yuv420p",str(base)],check=True,timeout=30)
            for path,loc in ((a,"center"),(b,"left"),(c,"center")):
                subprocess.run(["ffmpeg","-v","error","-i",str(base),"-map","0:v:0","-c","copy",
                    "-chroma_sample_location",loc,str(path)],check=True,timeout=30)
            def digest(path,args):
                return hashlib.sha256(subprocess.check_output(["ffmpeg","-v","error","-i",str(path),
                    "-map","0:v:0",*args,"-"],timeout=30)).hexdigest()
            for path in (b,c):
                for args in (["-c","copy","-f","hash"],["-an","-pix_fmt","yuv420p","-f","rawvideo"]):
                    self.assertEqual(digest(a,args),digest(path,args))
            self.assertEqual([probe(p)["chroma_location"] for p in (a,b,c)],["center","left","center"])
            self.assertEqual([r["state"] for r in compare(probe(a),probe(b),["chroma_location","pix_fmt"])["fields"]],
                             ["difference","match"])
            self.assertTrue(compare(probe(a),probe(c),["chroma_location","pix_fmt"])["matches"])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"requires FFmpeg and ffprobe")
    def test_pixel_format_distinguishes_equal_common_rgb_conversion(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);a=root/"eight.mkv";b=root/"ten.mkv"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=black:size=64x64:rate=4:duration=1",
                "-an","-c:v","ffv1","-pix_fmt","yuv420p",str(a)],check=True,timeout=30)
            subprocess.run(["ffmpeg","-v","error","-i",str(a),"-vf","format=yuv420p10le",
                "-an","-c:v","ffv1",str(b)],check=True,timeout=30)
            self.assertEqual([probe(p)["pix_fmt"] for p in (a,b)],["yuv420p","yuv420p10le"])
            for mode in ("yuv420p","rgb24"):
                def decoded(path):
                    return subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-map","0:v:0",
                        "-an","-pix_fmt",mode,"-f","rawvideo","-"],timeout=30)
                x,y=decoded(a),decoded(b)
                self.assertEqual(x,y);self.assertGreater(len(x),0)
            self.assertEqual(compare(probe(a),probe(b),["pix_fmt"])["fields"][0]["state"],"difference")
