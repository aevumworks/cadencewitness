import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from apng16_png_sequence import static_png,static_encode
from apng16_frames import chunk

class APNGSequenceTests(unittest.TestCase):
    def test_static_samples_and_out_of_scope(self):
        raw=b"\x12\x34"*6
        content=static_encode(3,2,1,raw)
        self.assertEqual(static_png(content),((3,2,1),raw))
        with self.assertRaises(ValueError):static_png(content[:-1])
        with self.assertRaises(ValueError):static_png(content[:33]+chunk(b"tEXt",b"k\0v")+content[33:])

    def test_actual_pack_unpack_and_refusals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);rows=[]
            for i in range(2):
                name=f"{i}.png";raw=static_encode(2,2,1,bytes([12,i])*4);(root/name).write_bytes(raw)
                rows.append({"name":name,"sha256":hashlib.sha256(raw).hexdigest(),"delay":[i+1,10]})
            plan={"format":"png16-sequence-v1","width":2,"height":2,"channels":1,"plays":0,"frames":rows}
            approved=root/"plan.json";approved.write_text(json.dumps(plan));pin=hashlib.sha256(approved.read_bytes()).hexdigest()
            out=root/"anim.png";directory=root/"new";cmd=[sys.executable,"-S","-B",str(Path(__file__).with_name("apng16_png_sequence.py"))]
            pack=["pack",str(approved),str(out),"--plan-sha256"]
            self.assertEqual(subprocess.run(cmd+pack+["0"*64],capture_output=True).returncode,2)
            self.assertFalse(out.exists())
            self.assertEqual(subprocess.run(cmd+pack+[pin],capture_output=True).returncode,0)
            original=out.read_bytes();self.assertEqual(subprocess.run(cmd+pack+[pin],capture_output=True).returncode,2)
            unpack=["unpack",str(out),str(directory),"--source-sha256",hashlib.sha256(original).hexdigest()]
            self.assertEqual(subprocess.run(cmd+unpack,capture_output=True).returncode,0)
            self.assertEqual(subprocess.run(cmd+unpack,capture_output=True).returncode,2)
            self.assertEqual(out.read_bytes(),original)
            new_plan=directory/"generated-sequence.json";new_pin=hashlib.sha256(new_plan.read_bytes()).hexdigest()
            new_out=root/"roundtrip.png"
            repack=["pack",str(new_plan),str(new_out),"--plan-sha256",new_pin]
            self.assertEqual(subprocess.run(cmd+repack,capture_output=True).returncode,0)
            self.assertEqual(new_out.read_bytes(),original)
            (root/rows[0]["name"]).write_bytes(static_encode(2,2,1,b"\x0c\x01"*4))
            check=["verify",str(approved),str(out),"--plan-sha256",pin]
            self.assertEqual(subprocess.run(cmd+check,capture_output=True).returncode,2)
            self.assertEqual(out.read_bytes(),original)

if __name__=="__main__":
    unittest.main()
