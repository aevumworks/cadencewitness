import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parent
DIGEST="eb0630208aa6912e051556a1764c460928727b5c3fb25f162734c475d0d09151"


class RGBKit(unittest.TestCase):
    def test_fixed_read_only(self):
        archive=ROOT/"decoded-rgb-kit.zip"
        self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(),DIGEST)
        with tempfile.TemporaryDirectory() as directory, zipfile.ZipFile(archive) as z:
            d=Path(directory)
            wanted={x.name for x in (ROOT/"decoded-rgb-demo").iterdir()}|{"README.md","LICENSE","decoded_rgb_receipt.py","decoded_rgb_stage.py"}
            self.assertEqual(set(z.namelist()),wanted)
            for x in (ROOT/"decoded-rgb-demo").iterdir():
                self.assertEqual(z.read(x.name),x.read_bytes())
            for name in ("decoded_rgb_receipt.py","decoded_rgb_stage.py"):
                self.assertEqual(z.read(name),(ROOT/name).read_bytes())
            z.extractall(d)
            before={p.name:p.read_bytes() for p in d.iterdir()}
            cmd=[sys.executable,"-I","-S",str(d/"decoded_rgb_receipt.py"),"approved.rgb"]
            tail=["--width","32","--height","16","--tolerance","3","--source-sha256",
                  hashlib.sha256(before["approved.rgb"]).hexdigest()]
            for name,want in (("wrong.rgb",1),("restored.rgb",0)):
                r=subprocess.run(cmd+[name]+tail,cwd=d,capture_output=True)
                self.assertEqual(r.returncode,want,r.stderr)
            self.assertEqual({p.name:p.read_bytes() for p in d.iterdir()},before)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"native tools required")
    def test_native_stage_and_preview(self):
        with tempfile.TemporaryDirectory() as directory, zipfile.ZipFile(ROOT/"decoded-rgb-kit.zip") as z:
            d=Path(directory);z.extractall(d)
            before={p.name:p.read_bytes() for p in d.iterdir()}
            pin=hashlib.sha256(before["approved-plan.json"]).hexdigest()
            cmd=[sys.executable,"-S",str(d/"decoded_rgb_stage.py"),"approved-plan.json","candidate.mkv",
                 "approved.rgb","new.mkv","--plan-sha256",pin]
            r=subprocess.run(cmd,cwd=d,capture_output=True)
            self.assertEqual(r.returncode,0,r.stderr)
            result=json.loads(r.stdout);self.assertTrue(result["packet_unchanged"])
            self.assertTrue(result["yuv_unchanged"])
            self.assertEqual(subprocess.run(cmd,cwd=d,capture_output=True).returncode,2)
            self.assertEqual({n:(d/n).read_bytes() for n in before},before)
            from PIL import Image
            for name in ("approved","wrong","restored"):
                expected=Image.frombytes("RGB",(32,16),before[name+".rgb"]).resize(
                    (256,128),Image.Resampling.NEAREST)
                with Image.open(d/(name+".png")) as img:
                    self.assertEqual(img.convert("RGB").tobytes(),expected.tobytes())
