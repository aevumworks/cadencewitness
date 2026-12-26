from fractions import Fraction as F
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from frame_location_receipt import exact_ms, locate, receipt
from ffprobe_timestamps import probe


class FrameLocationTests(unittest.TestCase):
    def test_exact_intervals_and_unavailable(self):
        for t,w in [(F(0),0),(F(1,3),1),(F(2,3),2),(F(1),2)]:
            self.assertEqual(locate([F(-1),F(-2,3),F(-1,3)],t,F(4,3))["frame_ordinal"],w)
        for times,t,d in [([],F(0),F(1)),([F(0),F(0)],F(0),F(1)),
                          ([F(1),F(0)],F(0),F(2)),([F(0),F(1)],F(0),F(1)),
                          ([F(0)],F(-1),F(1)),([F(0)],F(1),F(1))]:
            with self.assertRaises(ValueError):
                locate(times,t,d)
        self.assertEqual(exact_ms("0.1"),F(1,10))
        self.assertEqual(exact_ms("1/3"),F(1,3))
        for bad in ("nan","inf","1/0","1e3"," 1"):
            with self.assertRaises(ValueError):
                exact_ms(bad)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg unavailable")
    def test_actual_lossless_takes_and_frame_recovery(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            frames=[bytes([i*50,20,220-i*50])*16*16 for i in range(4)]
            raw=root/"frames.rgb";raw.write_bytes(b"".join(frames))
            results=[]
            for name,pts in [("uniform",[6000,6060,6120,6180]),("variable",[6000,6040,6160,6200])]:
                folder=root/name;folder.mkdir()
                out=folder/"take.mkv"
                form=f"if(eq(N,0),{pts[0]},if(eq(N,1),{pts[1]},if(eq(N,2),{pts[2]},{pts[3]})))"
                subprocess.run(["ffmpeg","-v","error","-f","rawvideo","-pixel_format","rgb24",
                    "-video_size","16x16","-framerate","25","-i",str(raw),"-vf",f"settb=1/1000,setpts='{form}'",
                    "-fps_mode","passthrough","-enc_time_base","1:1000","-c:v","ffv1","-pix_fmt","bgr0",str(out)],
                    check=True,capture_output=True)
                times=probe(out)
                self.assertEqual(times,list(map(F,pts)))
                actual=subprocess.check_output(["ffmpeg","-v","error","-i",str(out),"-fps_mode","passthrough",
                                                "-f","rawvideo","-pix_fmt","rgb24","-"])
                self.assertEqual(actual,b"".join(frames))
                grid_errors=nearest_errors=0
                for elapsed in range(240):
                    # Independent explicit source-frame ownership oracle.
                    limits=pts[1:]+[6240]
                    expected=next(i for i,end in enumerate(limits) if 6000+elapsed<end)
                    got=locate(times,F(elapsed),F(240))["frame_ordinal"]
                    self.assertEqual(actual[got*768:(got+1)*768],frames[expected])
                    grid_errors+=elapsed//60!=expected
                    nearest_errors+=min(range(4),key=lambda i:abs(pts[i]-6000-elapsed))!=expected
                results.append((grid_errors,nearest_errors))
                r=receipt(out,F(115),F(240))
                self.assertEqual(r["frame_ordinal"],1)
                self.assertEqual(r,receipt(out,F(115),F(240)))
                cli=subprocess.check_output([sys.executable,str(Path(__file__).with_name("frame_location_receipt.py")),
                    str(out),"--elapsed-ms","115","--duration-ms","240"],text=True)
                self.assertEqual(json.loads(cli),r)
                if name=="uniform":
                    first=r
                else:
                    self.assertNotEqual(first["source_sha256"],r["source_sha256"])
            self.assertEqual(results,[(0,87),(80,97)])
