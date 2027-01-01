import hashlib
import unittest
from scene_partition_identity import review

def h(i):return hashlib.sha256(str(i).encode()).hexdigest()

class IdentityTest(unittest.TestCase):
    def test_equal_count_shift(self):
        source=[h(i) for i in range(40)]
        plan={"source":source,"cuts":[10,20,30]}
        received=[source[i:i+10] for i in range(0,40,10)]
        self.assertTrue(review(plan,received)["matched"])
        received[1]=source[11:21]
        result=review(plan,received)
        self.assertEqual(result["slots"][1]["first_difference"],0)
        self.assertFalse(result["matched"])
        received[3]=None
        result=review(plan,received)
        self.assertEqual(result["unverified"],1)
        self.assertEqual(result["slots"][1]["status"],"differs")
    def test_repeated_images_and_boundary(self):
        source=[h(0),h(0),h(1)]
        self.assertTrue(review({"source":source,"cuts":[2]},[source[:2],source[2:]])["matched"])
        self.assertFalse(review({"source":source,"cuts":[2]},[source[:1],source[2:]])["matched"])
        with self.assertRaises(ValueError):review({"source":source,"cuts":[2]},[[h(0)],[],[]])
        with self.assertRaises(ValueError):review({"source":source,"cuts":[2]},[["not-a-hash"]])
    def test_cli_pin_and_missing(self):
        import json
        from pathlib import Path
        import subprocess
        import sys
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"plan.json";o=Path(tmp)/"actual.json"
            p.write_text(json.dumps({"source":[h(0),h(1)],"cuts":[1]}))
            pin=hashlib.sha256(p.read_bytes()).hexdigest()
            command=[sys.executable,"-S","-B",str(Path(__file__).with_name("scene_partition_identity.py")),str(p),str(o),"--plan-sha256"]
            for observed,expected in [([[h(0)],[h(1)]],0),([[h(1)],[h(0)]],1),([[h(1)],None],2)]:
                o.write_text(json.dumps(observed))
                result=subprocess.run(command+[pin],capture_output=True,check=False)
                self.assertEqual(result.returncode,expected,result.stderr)
            self.assertEqual(subprocess.run(command+["0"*64],capture_output=True).returncode,2)
