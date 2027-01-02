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

    def test_twelve_staged_native_outputs(self):
        import hashlib
        import json
        import sys
        script=Path(__file__).with_name("apng_alpha_stage.py")
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder);p=d/"source.png";out=d/"delivered.rgba"
            for bg in (0,255):
                for a in (64,128,192):
                    for blend in (0,1):
                        source=fixture(bg,a,blend);p.write_bytes(source)
                        pin=hashlib.sha256(source).hexdigest()
                        cmd=[sys.executable,"-I","-S",str(script),str(p),str(out),"--source-sha256",pin]
                        proc=subprocess.run(cmd,capture_output=True)
                        self.assertEqual(proc.returncode,0,proc.stdout)
                        self.assertTrue(json.loads(proc.stdout)["published"])
                        saved=out.read_bytes()
                        self.assertTrue(review(source,saved)["accepted"])
                        self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
                        self.assertEqual(out.read_bytes(),saved)
                        self.assertEqual(p.read_bytes(),source)
                        out.unlink()
                        if blend:
                            from PIL import Image
                            from apng_alpha_stage import publish
                            candidate=d/"pillow.rgba"
                            with Image.open(io.BytesIO(source)) as im:
                                chunks=[]
                                for frame_index in range(2):
                                    im.seek(frame_index);chunks.append(im.convert("RGBA").tobytes())
                            candidate.write_bytes(b"".join(chunks))
                            self.assertFalse(publish(p,source,candidate,out)["published"])
                            self.assertFalse(out.exists())
