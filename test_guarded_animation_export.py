import hashlib,json,tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from guarded_animation_export import export

def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()

class GuardTests(unittest.TestCase):
    def test_short_and_surplus_block_before_capture(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);p=d/"p.json";dest=d/"out.gif"
            for values in ([100],[100]*4):
                p.write_text(json.dumps({"format":"GIF","source_frames":3,"loop":0,"options":{"duration":values}}))
                with patch("guarded_animation_export.capture") as capture:
                    r,code=export(d/"missing.gif",dest,p,"0"*64,hashfile(p),"exact")
                self.assertEqual((r["status"],code),("preflight_rejected",1))
                capture.assert_not_called();self.assertFalse(dest.exists())
    def test_existing_target_untouched(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);p=d/"p.json";dest=d/"out.png";dest.write_bytes(b"keep")
            p.write_text(json.dumps({"format":"PNG","source_frames":3,"loop":0,"options":{"duration":100}}))
            with patch("guarded_animation_export.capture") as capture:
                r,code=export(d/"missing.png",dest,p,"0"*64,hashfile(p),"exact")
            self.assertEqual((r["status"],code),("destination_exists",2))
            self.assertEqual(dest.read_bytes(),b"keep");capture.assert_not_called()
    def test_plan_requires_explicit_loop(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);p=d/"p.json";p.write_text(json.dumps({"format":"PNG","source_frames":3,"options":{"duration":100}}))
            with self.assertRaises(ValueError):export(d/"missing.png",d/"out.png",p,"0"*64,hashfile(p),"exact")
