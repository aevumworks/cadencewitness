import hashlib
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
from h264_aspect_layer_receipt import observe,container_moov,decoded_frame_review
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

    def test_bounded_frame_spans_and_missing_evidence(self):
        container={"width":320,"height":240,"pasp":"4/3"}
        good={"width":320,"height":240,"sample_aspect_ratio":"4:3"}
        bad=dict(good,sample_aspect_ratio="1:1")
        r=decoded_frame_review([x for _ in range(20) for x in (bad,good)],container)
        self.assertEqual(r["mismatched_frames"],20)
        self.assertEqual(r["span_count"],20)
        self.assertEqual(len(r["first_mismatch_spans"]),16)
        with self.assertRaises(ValueError):
            decoded_frame_review([dict(good,sample_aspect_ratio="N/A")],container)
        with self.assertRaises(ValueError):
            decoded_frame_review([],container)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"native media tools")
    def test_actual_midstream_aspect_drift_hidden_by_agreeing_summaries(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            def ff(*args):
                return subprocess.check_output(["ffmpeg","-nostdin","-v","error",*map(str,args)],timeout=30)
            for name,sar in (("square","1/1"),("wide","4/3")):
                ff("-f","lavfi","-i","testsrc2=size=320x240:rate=4","-t",1,
                   "-vf","setsar="+sar,"-c:v","libx264","-x264-params","repeat-headers=1",
                   "-bf",0,"-g",4,"-an","-f","h264",root/(name+".h264"))
            square=(root/"square.h264").read_bytes();wide=(root/"wide.h264").read_bytes()
            def remux(name,raw):
                h264=root/(name+".h264");h264.write_bytes(raw)
                mp4=root/(name+".mp4")
                ff("-framerate",4,"-i",h264,"-map","0:v:0","-c","copy","-aspect","4:3",mp4)
                return mp4
            variable=remux("drift",square+wide+square)
            elementary=root/"drift-extracted.h264"
            ff("-i",variable,"-map","0:v:0","-c","copy","-bsf:v","h264_mp4toannexb",
               "-f","h264",elementary)
            summary=subprocess.check_output(["ffprobe","-v","error","-show_entries",
                "stream=sample_aspect_ratio","-of","csv=p=0",str(elementary)],text=True,timeout=20).strip()
            self.assertIn(summary,("1:1","4:3"))
            selected=wide if summary=="4:3" else square
            coherent_base=remux("coherent",selected*3)
            for name,mp4 in (("drift",variable),("coherent",coherent_base)):
                data=mp4.read_bytes()
                # Original synthetic controls only: match the native summary by
                # changing the explicit pasp payload without touching packets.
                self.assertEqual(data.count(b"pasp"),1)
                offset=data.index(b"pasp")
                self.assertEqual(struct.unpack_from(">I",data,offset-4)[0],16)
                final=root/(name+"-fixed-pasp.mp4")
                n,d=map(int,summary.split(":"))
                final.write_bytes(data[:offset+4]+struct.pack(">II",n,d)+data[offset+12:])
            drift=root/"drift-fixed-pasp.mp4"; coherent=root/"coherent-fixed-pasp.mp4"
            self.assertTrue(observe(drift)["matched"])
            self.assertTrue(observe(coherent)["matched"])
            result=observe(drift,require_frames=True)
            self.assertFalse(result["matched"])
            self.assertEqual(result["decoded_frame_review"],{
                "decoded_frame_count":12,"mismatched_frames":8 if summary=="4:3" else 4,
                "first_mismatch_spans":[[0,3],[8,11]] if summary=="4:3" else [[4,7]],
                "span_count":2 if summary=="4:3" else 1})
            self.assertTrue(observe(coherent,require_frames=True)["matched"])
            def pixels(p):
                return ff("-i",p,"-pix_fmt","yuv420p","-f","hash","-hash","sha256","-")
            self.assertEqual(pixels(drift),pixels(coherent))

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
