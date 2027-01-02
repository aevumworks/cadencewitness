import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from decoded_rgb_receipt import review

ROOT=Path(__file__).resolve().parent


class DecodedRGB(unittest.TestCase):
    def test_channel_boundary(self):
        expected=bytes([0,10,255,12,30,100])
        observed=bytes([2,13,252,12,34,100])
        r=review(expected,observed,3)
        self.assertEqual(r,dict(accepted=False,maximum_channel_error=4,
                               violating_pixels=1,violating_channels=1,pixels=2))
        self.assertTrue(review(expected,observed,4)["accepted"])
        with self.assertRaises(ValueError):
            review(expected,observed[:-1],3)

    def test_cli_pin_and_scope(self):
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/"source.rgb";b=Path(d)/"observed.rgb"
            a.write_bytes(bytes([0,10,255]));b.write_bytes(bytes([0,13,255]))
            pin=hashlib.sha256(a.read_bytes()).hexdigest()
            cmd=[sys.executable,"-I","-S",str(ROOT/"decoded_rgb_receipt.py"),str(a),str(b),
                 "--width","1","--height","1","--tolerance","3","--source-sha256",pin]
            before=(a.read_bytes(),b.read_bytes())
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            b.write_bytes(bytes([0,14,255]))
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,1)
            self.assertEqual(subprocess.run(cmd[:-1]+["0"*64],capture_output=True).returncode,2)
            self.assertEqual(a.read_bytes(),before[0])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"native tools required")
    def test_native_sixteen_color_declared_copies(self):
        r=subprocess.run([sys.executable,"-B",str(ROOT/"decoded_rgb_native.py")],capture_output=True,check=True)
        actual=json.loads(r.stdout)
        expected=json.loads((ROOT/"decoded-rgb-observed.json").read_bytes())
        self.assertEqual(actual["source_sha256"],expected["source_sha256"])
        self.assertEqual(len(actual["cases"]),16)
        for row in actual["cases"]:
            self.assertTrue(row["yuv_unchanged"])
            if row["source_matrix"]==row["destination_matrix"] and row["source_range"]==row["destination_range"]:
                self.assertTrue(row["accepted"],row)
        # Native RGB conversion details may vary by version; no assertion
        # that every incorrect declaration must create an identical error.
