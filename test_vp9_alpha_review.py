from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from vp9_alpha_review import inspect


def available():
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        return False
    return "libvpx-vp9" in subprocess.check_output(["ffmpeg","-hide_banner","-encoders"],text=True) and "libvpx-vp9" in subprocess.check_output(["ffmpeg","-hide_banner","-decoders"],text=True)


@unittest.skipUnless(available(),"requires FFmpeg VP9 native and libvpx")
class VP9AlphaReviewTest(unittest.TestCase):
    def test_actual_alpha_projection(self):
        with TemporaryDirectory() as t:
            p=Path(t)
            for label,alpha in [
                ("mixed",bytes(0 if x<4 else 128 if x<12 else 255 for y in range(16) for x in range(16))),
                ("opaque",bytes([255])*256)]:
                with self.subTest(label=label):
                    src=bytes([100])*256+bytes([128])*128+alpha
                    path=p/(label+".webm")
                    subprocess.run(["ffmpeg","-v","error","-f","rawvideo","-pixel_format","yuva420p",
                       "-video_size","16x16","-framerate","1","-i","pipe:0","-an","-c:v","libvpx-vp9",
                       "-lossless","1","-pix_fmt","yuva420p",str(path)],input=src,check=True,capture_output=True)
                    before=sha256(path.read_bytes()).hexdigest()
                    r=inspect(path)
                    self.assertEqual(sha256(path.read_bytes()).hexdigest(),before)
                    self.assertEqual(r["reported_pixel_format"],"yuv420p")
                    self.assertEqual(r["reported_alpha_mode"],"1")
                    native=r["decoders"]["vp9"];lib=r["decoders"]["libvpx-vp9"]
                    self.assertEqual(native["opaque_pixels"],256)
                    self.assertEqual(lib["alpha_sha256"],sha256(alpha).hexdigest())
                    self.assertEqual(lib["transparent_pixels"],alpha.count(0))
                    self.assertEqual(lib["partial_alpha_pixels"],alpha.count(128))
                    self.assertEqual(r["different_alpha_pixels"],256-alpha.count(255))
                    self.assertEqual(r["same_observed_alpha"],label=="opaque")

    def test_invalid_input(self):
        with TemporaryDirectory() as t:
            path=Path(t)/"not-media.webm";path.write_bytes(b"not a media file")
            with self.assertRaises(subprocess.CalledProcessError):
                inspect(path)
