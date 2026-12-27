import io
import json
import re
import shutil
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from gif_playback_receipt import visible_rgba,observe,compare


class GifPlaybackTests(unittest.TestCase):
    def test_transparency_projection(self):
        from gif_loop_receipt import inspect
        from test_gif_loop_receipt import HEADER, IMAGE, TRAILER
        outside=HEADER+IMAGE[:5]+b"\x02\x00"+IMAGE[7:]+TRAILER
        with self.assertRaises(ValueError):inspect(outside,bounded_canvas=True)
        self.assertEqual(visible_rgba(bytes([17,49,250,0,1,2,3,255])),bytes([0,0,0,0,1,2,3,255]))
        for raw in (b"123",b"123\1"):
            with self.assertRaises(ValueError):visible_rgba(raw)

    @unittest.skipUnless(shutil.which("ffmpeg") and find_spec("PIL"),"optional actual FFmpeg and Pillow")
    def test_native_disposal_changes_following_frame(self):
        from PIL import Image
        palette=[0,0,0,200,0,0,0,0,200,0,200,0]+[0]*756
        def frame(index,box=None):
            im=Image.new("P",(32,32),0 if box else index)
            im.putpalette(palette)
            if box:im.paste(index,box)
            return im
        a,b,c=frame(1),frame(2,(2,2,12,12)),frame(3,(20,20,30,30))
        buf=io.BytesIO()
        a.save(buf,format="GIF",save_all=True,append_images=[b,c],duration=100,loop=0,
               transparency=0,disposal=[1,1,1],optimize=False)
        original=buf.getvalue()
        # Search only this authored fixture and require exactly three known GCE blocks.
        gces=list(re.finditer(b"\x21\xf9\x04\x05\x0a\x00\x00\x00",original))
        self.assertEqual(len(gces),3)
        pos=gces[1].start()+3
        expected=observe(original)
        self.assertEqual([f["duration_ms"] for f in expected["frames"]],[100]*3)
        with TemporaryDirectory() as td:
            root=Path(td);reference=root/"reference.gif";reference.write_bytes(original)
            for disposal,expected_pixel in ((1,(0,0,200,255)),(2,(0,0,0,0)),(3,(200,0,0,255))):
                with self.subTest(disposal=disposal):
                    raw=original[:pos]+bytes([(original[pos]&~28)|(disposal<<2)])+original[pos+1:]
                    self.assertEqual(sum(a!=b for a,b in zip(raw,original)),int(disposal!=1))
                    self.assertEqual(len(raw),len(original))
                    target=root/f"{disposal}.gif";target.write_bytes(raw)
                    observed=observe(raw);result=compare(expected,observed)
                    self.assertEqual(result["matches"],disposal==1)
                    self.assertEqual(result["frame_differences"],[] if disposal==1 else
                                     [{"frame":3,"fields":["visible_rgba_sha256"]}])
                    out=subprocess.check_output(["ffmpeg","-v","error","-nostdin","-i",str(target),
                         "-fps_mode","passthrough","-pix_fmt","rgba","-f","rawvideo","-"],timeout=20)
                    self.assertEqual(len(out),3*32*32*4)
                    with Image.open(io.BytesIO(raw)) as im:
                        for i in range(3):
                            im.seek(i)
                            native=visible_rgba(out[i*4096:(i+1)*4096])
                            pillow=visible_rgba(im.convert("RGBA").tobytes())
                            self.assertEqual(native,pillow)
                            if i==2:self.assertEqual(tuple(native[4*(5+5*32):4*(5+5*32)+4]),expected_pixel)
                    proc=subprocess.run([sys.executable,"gif_playback_receipt.py",str(reference),str(target)],
                                        capture_output=True,text=True,timeout=20)
                    self.assertEqual(proc.returncode,int(disposal!=1),proc.stderr)
                    self.assertEqual(json.loads(proc.stdout),result)
                    self.assertEqual(target.read_bytes(),raw)
            bad=root/"bad.gif";bad.write_bytes(original[:-1])
            proc=subprocess.run([sys.executable,"gif_playback_receipt.py",str(reference),str(bad)],
                                capture_output=True,text=True,timeout=20)
            self.assertEqual(proc.returncode,2)
            self.assertEqual(proc.stdout,"")


if __name__=="__main__":unittest.main()
