"""Require actual native decoded frames to agree with the independent receipt."""
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from apng_alpha_receipt import review
from apng_over_alpha_replay import fixture


class AlphaNative(unittest.TestCase):
    def test_twelve_actual_decoder_pairs(self):
        from PIL import Image
        ffmpeg=os.environ.get("FFMPEG","ffmpeg")
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"input.png"
            for bg in (0,255):
                for a in (64,128,192):
                    for blend in (0,1):
                        source=fixture(bg,a,blend);p.write_bytes(source)
                        with Image.open(io.BytesIO(source)) as im:
                            self.assertEqual(im.n_frames,2)
                            decoded=[]
                            for n in range(2):im.seek(n);decoded.append(im.convert("RGBA").tobytes())
                        ff=subprocess.check_output([ffmpeg,"-hide_banner","-loglevel","error","-ignore_loop","1",
                            "-i",str(p),"-fps_mode","passthrough","-f","rawvideo","-pix_fmt","rgba","-"])
                        self.assertTrue(review(source,ff)["accepted"])
                        failed=review(source,b"".join(decoded))
                        self.assertEqual(failed["accepted"],blend==0)
                        self.assertEqual(failed["changed_alpha"],blend)
