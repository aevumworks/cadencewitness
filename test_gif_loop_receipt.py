from importlib.util import find_spec
import json
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from gif_loop_receipt import inspect,review

# A tiny invented GIF89a: logical screen and global table, one image
# descriptor and data. Native FFmpeg/Pillow replay below validates real images.
HEADER=b"GIF89a"+struct.pack("<HHBBB",1,1,0x80,0,0)+b"\x00\x00\x00\xff\xff\xff"
IMAGE=b"\x2c"+struct.pack("<HHHHB",0,0,1,1,0)+b"\x02\x02\x44\x01\x00"
TRAILER=b"\x3b"

def extension(n):
    return b"\x21\xff\x0bNETSCAPE2.0\x03\x01"+struct.pack("<H",n)+b"\x00"


class GifLoopTests(unittest.TestCase):
    def test_structural_receipt_and_ambiguous_extensions(self):
        for ext,value in [(b"",None),(extension(0),0),(extension(1),1),(extension(65535),65535)]:
            self.assertEqual(inspect(HEADER+ext+IMAGE+TRAILER)["loop_count"],value)
        # A literal extension-looking string inside a data subblock is not a declaration.
        comment=b"\x21\xfe"+bytes([len(extension(2))])+extension(2)+b"\x00"
        self.assertIsNone(inspect(HEADER+comment+IMAGE+TRAILER)["loop_count"])
        for raw in (HEADER+extension(1)+extension(2)+IMAGE+TRAILER,
                    HEADER+IMAGE+extension(0)+TRAILER,
                    HEADER+extension(1).replace(b"NETSCAPE2.0",b"ANIMEXTS1.0")+IMAGE+TRAILER,
                    HEADER+extension(1)[:-1]+IMAGE+TRAILER,
                    HEADER+IMAGE,HEADER+IMAGE+TRAILER+b"extra"):
            with self.assertRaises(ValueError):inspect(raw)

    @unittest.skipUnless(shutil.which("ffmpeg") and find_spec("PIL"),"optional actual FFmpeg/Pillow")
    def test_native_gif_same_frames_different_loop_declarations(self):
        from PIL import Image
        with TemporaryDirectory() as tmp:
            root=Path(tmp);reference=None
            for loop in (-1,0,1,2):
                path=root/f"{loop}.gif"
                subprocess.run(["ffmpeg","-v","error","-nostdin","-f","lavfi","-i",
                                "testsrc=size=32x24:rate=2:duration=1.5","-loop",str(loop),str(path)],
                               check=True,capture_output=True,timeout=20)
                raw=path.read_bytes();expected=None if loop==-1 else loop
                with Image.open(path) as image:
                    self.assertEqual(image.info.get("loop"),expected)
                    self.assertEqual(image.n_frames,3)
                    frames=[]
                    for n in range(image.n_frames):
                        image.seek(n);frames.append((image.info.get("duration"),image.convert("RGBA").tobytes()))
                if reference is None:reference=frames
                else:self.assertEqual(frames,reference)
                self.assertTrue(review(path,expected)["matched"])
                self.assertEqual(review(path,expected)["image_descriptors"],3)
                for want,status in ((str(loop) if loop!=-1 else "absent",0),("65535",1)):
                    proc=subprocess.run([sys.executable,"gif_loop_receipt.py",str(path),"--expected-loop",want],
                                        capture_output=True,text=True)
                    self.assertEqual(proc.returncode,status,proc.stderr)
                    self.assertEqual(json.loads(proc.stdout)["loop_count"],expected)
                self.assertEqual(path.read_bytes(),raw)
                if loop==0:
                    # Two conflicting real application blocks, in opposite order.
                    i=raw.index(extension(0))
                    for origin in (i,i+len(extension(0))):
                        duplicate=raw[:origin]+extension(2)+raw[origin:]
                        bad=root/"duplicate.gif";bad.write_bytes(duplicate)
                        with Image.open(bad) as im:
                            self.assertEqual(im.n_frames,3)
                            print("native conflicting loop declaration",im.info.get("loop"))
                        with self.assertRaises(ValueError):inspect(duplicate)


if __name__=="__main__":unittest.main()
