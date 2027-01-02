import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from apng16_frames import encode,inspect,decoded,sha


class APNG16Tests(unittest.TestCase):
    def fixture(self):
        frames=[struct.pack(">8H",*range(i,8+i)) for i in (256,257)]
        plan={"width":4,"height":2,"channels":1,"plays":3,"frames":[
            {"name":f"frame-{i}.raw","sha256":sha(f),"delay":[1,i+2]} for i,f in enumerate(frames)]}
        return plan,frames

    def test_exact_low_bits_delays_and_crc(self):
        plan,frames=self.fixture();raw=encode(plan,frames);r=inspect(raw)
        self.assertEqual([x["sha256"] for x in r["frames"]],[sha(f) for f in frames])
        self.assertEqual([x["delay_seconds"] for x in r["frames"]],["1/2","1/3"])
        self.assertEqual(r["depth"],16);self.assertEqual(r["plays"],3)
        with self.assertRaises(ValueError):inspect(raw[:-1])
        changed=bytearray(raw);changed[-1]^=1
        with self.assertRaises(ValueError):inspect(bytes(changed))

    def test_all_filters_and_overrun(self):
        # Independent filter encoder based on explicit input bytes, not decoder output.
        rows=[bytes((29*y+113*x)%256 for x in range(8)) for y in range(5)]
        stream=bytearray();prev=bytes(8)
        for kind,row in enumerate(rows):
            stream.append(kind)
            for x,v in enumerate(row):
                a=row[x-2] if x>=2 else 0;b=prev[x];c=prev[x-2] if x>=2 else 0
                p=a+b-c
                candidates=[a,b,c]
                predictors=(0,a,b,(a+b)//2,min(candidates,key=lambda q:abs(p-q)))
                stream.append((v-predictors[kind])%256)
            prev=row
        self.assertEqual(decoded(zlib.compress(stream),4,5,1),b"".join(rows))
        with self.assertRaises(ValueError):decoded(zlib.compress(stream+b"x"),4,5,1)

    def test_actual_cli_same_high_byte_changed_low_byte(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);plan,frames=self.fixture()
            for row,raw in zip(plan["frames"],frames):(root/row["name"]).write_bytes(raw)
            source=root/"plan.json";source.write_text(json.dumps(plan),encoding="utf-8");pin=sha(source.read_bytes())
            output=root/"动画.png"
            cmd=[sys.executable,"-S","-B",str(Path(__file__).with_name("apng16_frames.py"))]
            def invoke(mode,path,digest=pin):
                return subprocess.run(cmd+[mode,str(source),str(path),"--plan-sha256",digest],capture_output=True)
            self.assertEqual(invoke("pack",output).returncode,0)
            raw=output.read_bytes()
            self.assertEqual(invoke("pack",output).returncode,2);self.assertEqual(output.read_bytes(),raw)
            self.assertEqual(invoke("verify",output,"0"*64).returncode,2)
            changed=bytearray(frames[0]);changed[1]^=1
            alternate=dict(plan,frames=[dict(plan["frames"][0],sha256=sha(bytes(changed))),plan["frames"][1]])
            other=root/"changed.png";other.write_bytes(encode(alternate,[bytes(changed),frames[1]]))
            self.assertEqual(invoke("verify",other).returncode,1)
            self.assertEqual((root/plan["frames"][0]["name"]).read_bytes(),frames[0])

if __name__=="__main__":
    unittest.main()
