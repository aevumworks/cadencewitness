import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile
ROOT=Path(__file__).resolve().parent

class APNGAlphaKit(unittest.TestCase):
    def test_actual_fixed_artifacts(self):
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder)
            with ZipFile(ROOT/"apng-alpha-kit.zip") as z:
                self.assertEqual(len([n for n in z.namelist() if n.endswith(".png")]),12)
                self.assertEqual(len([n for n in z.namelist() if n.endswith(".rgba")]),24)
                for name in ("apng_alpha_receipt.py","apng_playback_receipt.py","apng_alpha_stage.py","apng_alpha_kit_demo.py"):
                    self.assertEqual(z.read(name),(ROOT/name).read_bytes())
                z.extractall(d)
            p=subprocess.run([sys.executable,"-I","-S",str(d/"apng_alpha_kit_demo.py")],capture_output=True)
            self.assertEqual(p.returncode,0,p.stderr)
            rows=json.loads(p.stdout)
            self.assertEqual(len(rows),24)
            self.assertEqual(sum(r["code"] for r in rows),6)
            self.assertTrue(all(r["code"]==0 for r in rows if "ffmpeg" in r["output"]))
