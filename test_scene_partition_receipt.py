import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from scene_partition_receipt import partition,review

ROOT=Path(__file__).resolve().parent
class SceneTests(unittest.TestCase):
    def test_native_cases(self):
        rows=json.loads((ROOT/"scene-partition-observed.json").read_bytes())["cases"]
        self.assertEqual(len(rows),12)
        self.assertEqual(sum(r["naive"]["missing_frames"] for r in rows),110)
        for r in rows:
            self.assertTrue(r["complete"]["matched"]);self.assertFalse(r["naive"]["matched"])
    def test_boundaries_and_overlap(self):
        plan={"total_frames":100,"cuts":[10,60]}
        self.assertEqual(partition(100,[10,60]),[[0,10],[10,60],[60,100]])
        self.assertEqual(review(plan,[[10,60]])["missing_frames"],50)
        self.assertEqual(review(plan,[[0,60],[10,100]])["overlapping_frames"],50)
        self.assertFalse(review(plan,[[60,100],[0,10],[10,60]])["matched"])
        self.assertEqual(partition(10**12,[]),[[0,10**12]])
        for wrong in ([0],[100],[2,2],[9,2],[True]):
            with self.assertRaises(ValueError):partition(100,wrong)
    def test_cli_readonly(self):
        with TemporaryDirectory(prefix="scene tests ") as tmp:
            p=Path(tmp)/"plan.json";r=Path(tmp)/"actual.json"
            plan={"total_frames":20,"cuts":[5,15]};p.write_text(json.dumps(plan))
            raw=p.read_bytes();pin=hashlib.sha256(raw).hexdigest()
            command=[sys.executable,"-S","-B",str(ROOT/"scene_partition_receipt.py"),str(p)]
            for data,code in (([[0,5],[5,15],[15,20]],0),([[5,15]],1)):
                r.write_text(json.dumps(data));before=r.read_bytes()
                out=subprocess.run([*command,str(r),"--plan-sha256",pin],capture_output=True)
                self.assertEqual(out.returncode,code,out.stderr)
                self.assertEqual(r.read_bytes(),before);self.assertEqual(p.read_bytes(),raw)
            self.assertEqual(json.loads(subprocess.check_output([*command,"--plan-sha256",pin])),[[0,5],[5,15],[15,20]])
