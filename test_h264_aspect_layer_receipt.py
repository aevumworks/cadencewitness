import hashlib
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
from h264_aspect_layer_receipt import observe,container_moov
from test_clean_aperture_receipt import box


def moov(pasp):
    visual=bytearray(78);struct.pack_into(">HH",visual,24,320,240)
    for values in pasp:
        visual+=box(b"pasp",struct.pack(">II",*values))
    stsd=box(b"stsd",b"\0"*4+struct.pack(">I",1)+box(b"avc1",visual))
    return box(b"moov",box(b"trak",box(b"mdia",box(b"hdlr",b"\0"*8+b"vide")+box(b"minf",box(b"stbl",stsd)))))


class AspectLayerTests(unittest.TestCase):
    def test_pasp_explicit_and_ambiguous(self):
        self.assertEqual(container_moov(moov([(8,6)]))["pasp"],"4/3")
        self.assertIsNone(container_moov(moov([]))["pasp"])
        for p in [[(0,1)],[(1,0)],[(1,1),(1,1)]]:
            with self.assertRaises(ValueError):
                container_moov(moov(p))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"native media tools")
    def test_actual_pasp_and_elementary_sar_disagree_despite_equal_pixels(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            a,b,c=(root/n for n in ("source.mp4","wide.mp4","coherent-wide.mp4"))
            def ff(*args):
                return subprocess.check_output(["ffmpeg","-nostdin","-v","error",*map(str,args)],timeout=30)
            ff("-f","lavfi","-i","testsrc2=size=320x240:rate=4","-t",1,
               "-c:v","libx264","-pix_fmt","yuv420p","-an",a)
            ff("-i",a,"-map","0:v:0","-c","copy","-aspect","16:9",b)
            ff("-i",a,"-map","0:v:0","-c","copy","-bsf:v","h264_metadata=sample_aspect_ratio=4/3",
               "-aspect","16:9",c)
            before=[hashlib.sha256(p.read_bytes()).hexdigest() for p in (a,b,c)]
            result=[observe(p) for p in (a,b,c)]
            self.assertEqual([r["matched"] for r in result],[True,False,True])
            self.assertEqual([r["container"]["pasp"] for r in result],["1","4/3","4/3"])
            self.assertEqual([r["elementary_sar"] for r in result],["1","1","4/3"])
            pixel=lambda p:ff("-i",p,"-map","0:v:0","-pix_fmt","yuv420p","-f","hash","-hash","sha256","-")
            self.assertEqual(pixel(a),pixel(b));self.assertEqual(pixel(b),pixel(c))
            packet=lambda p:ff("-i",p,"-map","0:v:0","-c","copy","-f","hash","-hash","sha256","-")
            self.assertEqual(packet(a),packet(b))
            self.assertEqual(before,[hashlib.sha256(p.read_bytes()).hexdigest() for p in (a,b,c)])

if __name__=="__main__":
    unittest.main()
