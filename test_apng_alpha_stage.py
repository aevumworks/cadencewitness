import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from apng_over_alpha_replay import fixture
from apng_alpha_stage import publish

ROOT=Path(__file__).resolve().parent
class AlphaStageOffline(unittest.TestCase):
    def test_reject_bad_alpha_preserve_existing(self):
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder);p=d/"source.png";s=d/"stage";out=d/"output"
            raw=fixture(0,128,1);p.write_bytes(raw)
            s.write_bytes(bytes(12)+bytes([0,0,128,64]))
            self.assertFalse(publish(p,raw,s,out)["published"])
            self.assertFalse(out.exists())
            s.write_bytes(bytes(12)+bytes([0,0,255,128]))
            out.write_bytes(b"old")
            with self.assertRaises(FileExistsError):publish(p,raw,s,out)
            self.assertEqual(out.read_bytes(),b"old")
            p.write_bytes(raw+b"modified")
            out.unlink()
            with self.assertRaises(ValueError):publish(p,raw,s,out)
            self.assertFalse(out.exists())

    def test_bad_pin_and_unsupported_before_decoder(self):
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder);p=d/"source.png";out=d/"output"
            raw=fixture(0,128,1);p.write_bytes(raw)
            cmd=[sys.executable,"-I","-S",str(ROOT/"apng_alpha_stage.py"),str(p),str(out),
                 "--source-sha256","0"*64,"--ffmpeg",str(d/"nonexistent")]
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
            self.assertFalse(out.exists())
            self.assertEqual(p.read_bytes(),raw)

            p.write_bytes(b"not an APNG")
            cmd[-3]=hashlib.sha256(p.read_bytes()).hexdigest()
            proc=subprocess.run(cmd,capture_output=True)
            self.assertEqual(proc.returncode,2)
            self.assertFalse(out.exists())
