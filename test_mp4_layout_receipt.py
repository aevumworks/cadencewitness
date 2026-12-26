import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from mp4_layout_receipt import review


def box(kind,data=b"",extended=False):
    return (struct.pack(">I4sQ",1,kind,16+len(data)) if extended else
            struct.pack(">I4s",8+len(data),kind))+data


class MP4LayoutTests(unittest.TestCase):
    def test_bounded_header_inventory(self):
        f=box(b"ftyp",b"isom")
        m=box(b"moov",b"fake",True)
        d=box(b"mdat",b"0"*50000)
        with TemporaryDirectory() as td:
            p=Path(td)/"layout.mp4"
            for data,expected in ((f+m+d,True),(f+d+m,False),(f+m+struct.pack(">I4s",0,b"mdat")+b"data",True)):
                p.write_bytes(data);r=review(p)
                self.assertIs(r["moov_before_mdat"],expected)
                self.assertLess(r["box_header_bytes_read"],40)
                self.assertEqual(p.read_bytes(),data)
            for bad in (f+m+d+b"x",f+m+m+d,f+box(b"moof")+m+d,
                        f+struct.pack(">I4s",7,b"moov")+d,
                        f+struct.pack(">I4sQ",1,b"moov",999999)+d):
                p.write_bytes(bad)
                with self.assertRaises(ValueError):review(p)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                         "optional native FFmpeg fixtures")
    def test_actual_faststart_same_packets_and_frames(self):
        def ff(*args):
            return subprocess.check_output(["ffmpeg","-nostdin","-v","error",*map(str,args)],timeout=30)
        def packets(p):
            return json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0",
                "-show_packets","-show_data_hash","sha256","-show_entries",
                "packet=pts,dts,duration,size,data_hash","-of","json",str(p)],timeout=30))["packets"]
        with TemporaryDirectory() as td:
            root=Path(td);tail,fast,fragmented=(root/n for n in ("tail.mp4","fast.mp4","fragmented.mp4"))
            ff("-f","lavfi","-i","testsrc2=size=64x48:rate=4:d=2","-c:v","mpeg4","-q:v","4",tail)
            ff("-i",tail,"-c","copy","-movflags","+faststart",fast)
            ff("-i",tail,"-c","copy","-movflags","+frag_keyframe+empty_moov",fragmented)
            original={p:p.read_bytes() for p in (tail,fast,fragmented)}
            self.assertEqual(len(packets(tail)),8)
            self.assertEqual(packets(tail),packets(fast))
            a,b=[ff("-i",p,"-f","rawvideo","-pix_fmt","rgb24","-") for p in (tail,fast)]
            self.assertEqual(a,b)
            self.assertEqual(len(a),8*64*48*3)
            self.assertNotEqual(hashlib.sha256(original[tail]).digest(),hashlib.sha256(original[fast]).digest())
            script=Path(__file__).with_name("mp4_layout_receipt.py")
            for p,code in ((tail,1),(fast,0),(fragmented,2)):
                r=subprocess.run([sys.executable,str(script),str(p)],capture_output=True)
                self.assertEqual(r.returncode,code,r.stderr)
                if code!=2:
                    self.assertEqual(json.loads(r.stdout),review(p))
                else:self.assertEqual(r.stdout,b"")
            self.assertEqual(original,{p:p.read_bytes() for p in original})


if __name__=="__main__":unittest.main()
