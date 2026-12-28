import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from timeline_batch_receipt import read_plan,assess,sha256

class TimelineBatchTests(unittest.TestCase):
    def test_plan_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);ref=root/"ref";out=root/"out";ref.mkdir();out.mkdir()
            (ref/"a").write_bytes(b"a");(out/"a").write_bytes(b"a")
            plan=[{"id":"one","reference":"a","candidate":"a","reference_sha256":sha256(ref/"a")},
                  {"id":"two","reference":"a","candidate":"b","reference_sha256":sha256(ref/"a")}]
            f=root/"plan";f.write_text(json.dumps(plan));pin=sha256(f)
            r=assess(read_plan(f,pin),ref,out,lambda a,b:{"matched": True})
            self.assertEqual(r["input_ids_by_status"],{"matches":["one"],"differs":[],"unverified":["two"]})
            with self.assertRaises(ValueError):read_plan(f,"0"*64)
            f.write_text(json.dumps(plan+[plan[0]]))
            with self.assertRaises(ValueError):read_plan(f,sha256(f))
            with self.assertRaises(ValueError):assess(plan,ref,ref)
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
    def test_native_slot_identity(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);ref=root/"ref";out=root/"out";ref.mkdir();out.mkdir()
            def encode(color,path):
                subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",f"color=c={color}:s=64x48:r=4:d=1",
                    "-c:v","libx264","-crf","0","-pix_fmt","yuv420p",str(path)],check=True)
            for name,color in (("甲.mp4","red"),("乙.mp4","blue"),("丙.mp4","green")):encode(color,ref/name)
            shutil.copyfile(ref/"甲.mp4",out/"甲.mp4")
            shutil.copyfile(ref/"甲.mp4",out/"乙.mp4")
            plan=[{"id":str(i),"reference":n,"candidate":n,"reference_sha256":sha256(ref/n)} for i,n in enumerate(("甲.mp4","乙.mp4","丙.mp4"))]
            f=root/"plan.json";f.write_text(json.dumps(plan))
            cmd=[sys.executable,"-S","-B","timeline_batch_receipt.py",str(f),str(ref),str(out),"--require-manifest-sha256",sha256(f)]
            p=subprocess.run(cmd,capture_output=True);self.assertEqual(p.returncode,2,p.stderr)
            result=json.loads(p.stdout)
            self.assertEqual(result["input_ids_by_status"],{"matches":["0"],"differs":["1"],"unverified":["2"]})
            # Wrong clip retains exact PTS, frames and duration.
            bad=result["inputs"][1]["receipt"]
            self.assertTrue(bad["same_exact_pts"] and bad["same_reported_stream_duration"])
            self.assertFalse(bad["same_decoded_frame_sequence"])
            shutil.copyfile(ref/"丙.mp4",out/"丙.mp4")
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,1)
            shutil.copyfile(ref/"乙.mp4",out/"乙.mp4")
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            (ref/"甲.mp4").write_bytes(b"changed reference")
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
