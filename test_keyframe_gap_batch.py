import csv
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from keyframe_gap_batch import assess,read_plan


class KeyframeGapBatchTests(unittest.TestCase):
    def test_manifest_and_aggregate_fail_closed(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);manifest=root/"contract.csv"
            header="id,path,duration_ms,max_gap_ms,expected_frames,video_stream\n"
            manifest.write_text(header+"a,a.mp4,2000,250,24,0\nb,b.mp4,2000,250,24,0\nc,c.mp4,2000,250,24,0\n")
            (root/"a.mp4").touch();(root/"b.mp4").touch()
            sha,plan=read_plan(manifest)
            def check(path,*_):
                return {"matches":True,"frames":24 if path.name=="a.mp4" else 23}
            result=assess(root,plan,sha,check)
            self.assertEqual(result["input_count"],3)
            self.assertEqual(result["input_ids_by_status"],{"matches":["a"],"differs":["b"],"unverified":["c"]})
            self.assertEqual(result["status"],"unverified")
            self.assertEqual(result["manifest_sha256"],hashlib.sha256(manifest.read_bytes()).hexdigest())
            for rows in ["a,../x,2000,250,24,0\n","a,C:/x,2000,250,24,0\n","a,a.mp4,2000,250,24,0\na,b.mp4,2000,250,24,0\n",
                         "a,a.mp4,2000,250,24,0\nb,a.mp4,2000,250,24,0\n","a,a.mp4,2000,250,0,0\n"]:
                manifest.write_text(header+rows)
                with self.assertRaises(ValueError):read_plan(manifest)
            manifest.write_text(header+"a,a.mp4,2000,250,24,0\n")
            with self.assertRaises(ValueError):read_plan(manifest,"0"*64)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"requires FFmpeg and ffprobe")
    def test_native_three_deliveries_and_missing_file(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);folder=root/"影片 空格";folder.mkdir();manifest=root/"contract.csv"
            names=["good.mp4","sparse.mp4","short.mp4"]
            for name,g,n in zip(names,(1,12,1),(24,24,23)):
                p=folder/name
                subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i","testsrc2=size=96x64:rate=12:d=2",
                                "-an","-c:v","libx264","-qp","0","-g",str(g),"-keyint_min",str(g),
                                "-sc_threshold","0","-bf","0","-frames:v",str(n),"-pix_fmt","yuv420p",str(p)],
                               check=True,timeout=45)
            before={p:p.read_bytes() for p in folder.iterdir()}
            def write(ids):
                with manifest.open("w",encoding="utf-8-sig",newline="") as f:
                    w=csv.writer(f);w.writerow(["id","path","duration_ms","max_gap_ms","expected_frames","video_stream"])
                    w.writerows((name,name+".mp4","2000","250","24","0") for name in ids)
            script=Path(__file__).with_name("keyframe_gap_batch.py")
            for ids,status in [(["good"],0),(["good","sparse","short"],1),(["good","sparse","short","missing"],2)]:
                write(ids);pin=hashlib.sha256(manifest.read_bytes()).hexdigest()
                command=[sys.executable,str(script),str(manifest),str(folder),"--require-manifest-sha256",pin]
                p=subprocess.run(command,capture_output=True,timeout=60)
                self.assertEqual(p.returncode,status,p.stderr)
                result=json.loads(p.stdout)
                self.assertEqual(result["input_count"],len(ids))
                self.assertEqual(result["manifest_sha256"],pin)
                self.assertEqual(result["input_ids_by_status"]["matches"],["good"])
                if status:
                    self.assertEqual(result["input_ids_by_status"]["differs"],["sparse","short"])
                    short=result["inputs"][2]
                    self.assertTrue(short["receipt"]["matches"])
                    self.assertFalse(short["frame_count_matches"])
                if status==2:self.assertEqual(result["input_ids_by_status"]["unverified"],["missing"])
            wrong=subprocess.run(command[:-1]+["0"*64],capture_output=True,timeout=10)
            self.assertEqual(wrong.returncode,2);self.assertEqual(json.loads(wrong.stdout)["input_count"],0)
            self.assertEqual(before,{p:p.read_bytes() for p in folder.iterdir()})
            print("Native keyframe batch: 4 CLI outcomes; short clip passes gap but fails approved frame count")
