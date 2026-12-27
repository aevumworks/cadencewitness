import hashlib
import json
from fractions import Fraction
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from keyframe_gap_receipt import receipt,review


class KeyframeGapTests(unittest.TestCase):
    def test_exact_bound_tail_and_first_key(self):
        frames=[{"pts":1000+i*100,"key_frame":int(i in {0,3})} for i in range(5)]
        r=review(frames,"1/1000",Fraction(500),Fraction(300))
        self.assertTrue(r["matches"]);self.assertEqual(r["max_keyframe_interval_ms"],"300")
        self.assertFalse(review(frames,"1/1000",Fraction(500),Fraction(299))["matches"])
        self.assertFalse(review(frames,"1/1000",Fraction(700),Fraction(300))["matches"])
        frames[0]["key_frame"]=0
        self.assertFalse(review(frames,"1/1000",Fraction(500),Fraction(300))["matches"])
        frames[3]["key_frame"]=0
        self.assertIsNone(review(frames,"1/1000",Fraction(500),Fraction(300))["max_keyframe_interval_ms"])
        with self.assertRaises(ValueError):review(frames,"1/1000",Fraction(400),Fraction(300))
        with self.assertRaises(ValueError):review([frames[1],frames[0]],"1/1000",Fraction(500),Fraction(300))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"requires FFmpeg and ffprobe")
    def test_native_lossless_equal_frames_different_gop(self):
        def ff(*args):
            return subprocess.check_output(["ffmpeg","-nostdin","-v","error",*map(str,args)],timeout=45)
        with TemporaryDirectory() as tmp:
            paths=[]
            for g in (1,12):
                p=Path(tmp)/f"gop{g}.mp4"
                ff("-f","lavfi","-i","testsrc2=size=96x64:rate=12:d=2","-an",
                   "-c:v","libx264","-qp","0","-g",g,"-keyint_min",g,"-sc_threshold","0","-bf","0","-pix_fmt","yuv420p",p)
                paths.append(p)
            before=[p.read_bytes() for p in paths]
            raw=[ff("-i",p,"-an","-pix_fmt","yuv420p","-f","rawvideo","-") for p in paths]
            self.assertEqual(raw[0],raw[1]);self.assertEqual(len(raw[0]),24*96*64*3//2)
            # Independently verify the actual presentation times are identical.
            def pts(p):
                data=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0",
                    "-show_frames","-show_streams","-show_entries","frame=pts:stream=time_base","-of","json",str(p)],timeout=45))
                return [Fraction(f["pts"])*Fraction(data["streams"][0]["time_base"]) for f in data["frames"]]
            self.assertEqual(pts(paths[0]),pts(paths[1]))
            script=Path(__file__).with_name("keyframe_gap_receipt.py")
            for p,status,count,maximum,content in zip(paths,(0,1),(24,2),("250/3","1000"),before):
                r=receipt(p,Fraction(2000),Fraction(250))
                self.assertEqual((r["matches"],r["reported_keyframes"],r["max_keyframe_interval_ms"]),(status==0,count,maximum))
                result=subprocess.run([sys.executable,str(script),str(p),"--duration-ms","2000","--max-gap-ms","250"],
                                      capture_output=True,timeout=50)
                self.assertEqual(result.returncode,status,result.stderr)
                self.assertEqual(json.loads(result.stdout),r)
                self.assertEqual(r["source_sha256"],hashlib.sha256(content).hexdigest())
                self.assertEqual(p.read_bytes(),content)
            print("Native lossless H.264: identical 24 decoded frames/PTS, reported keyframe max gap 250/3 vs 1000 ms")
