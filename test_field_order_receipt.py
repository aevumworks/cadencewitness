import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from field_order_receipt import compare, probe


class FieldOrderReceiptTests(unittest.TestCase):
    def test_sequence_not_just_histogram_or_count(self):
        a={"stream_field_order":"tb","flags":["top_first","bottom_first"]}
        b={"stream_field_order":"tb","flags":list(reversed(a["flags"]))}
        r=compare(a,b)
        self.assertFalse(r["matches"])
        self.assertEqual(r["reference_flags"],r["delivered_flags"])
        self.assertEqual(r["overlap_mismatch_count"],2)
        self.assertFalse(compare(a,{"stream_field_order":"tb","flags":a["flags"]+["top_first"]})["matches"])
        self.assertTrue(compare(a,a)["matches"])

    def test_missing_stream_and_frame_evidence_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture.mkv"
            p.touch()
            for stream,frames in (
                ({"field_order":"unknown"},[{"interlaced_frame":0}]),
                ({"field_order":"tb"},[{"interlaced_frame":1}]),
                ({"field_order":"tb"},[{"interlaced_frame":True,"top_field_first":1}]),
                ({"field_order":"tb"},[]),
            ):
                payload={"streams":[stream],"frames":frames}
                with patch("field_order_receipt.subprocess.run",
                           return_value=subprocess.CompletedProcess([],0,json.dumps(payload),"")):
                    with self.assertRaises(ValueError):
                        probe(p)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"requires native FFmpeg")
    def test_native_field_metadata_changes_deinterlace_not_plain_pixels(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            paths={}
            for mode in ("prog","tff","bff"):
                p=root/(mode+".mkv")
                paths[mode]=p
                subprocess.run(["ffmpeg","-v","error","-nostdin","-f","lavfi","-i",
                                "testsrc2=size=64x48:rate=8:duration=1","-vf","setfield="+mode,
                                "-c:v","ffv1",str(p)],check=True,timeout=30)
            source={k:p.read_bytes() for k,p in paths.items()}
            def decode(p,filter_on):
                effect=["-vf","yadif=mode=send_field:parity=auto:deint=interlaced","-fps_mode","passthrough"] if filter_on else []
                return subprocess.check_output(["ffmpeg","-v","error","-nostdin","-i",str(p),
                    *effect,"-f","rawvideo","-pix_fmt","yuv420p","-"],timeout=30)
            raw={k:decode(p,False) for k,p in paths.items()}
            self.assertEqual(len(set(raw.values())),1)
            self.assertEqual(len(raw["prog"]),8*64*48*3//2)
            deint={k:decode(p,True) for k,p in paths.items()}
            self.assertEqual([len(deint[k])//(64*48*3//2) for k in ("prog","tff","bff")],[8,16,16])
            self.assertNotEqual(hashlib.sha256(deint["tff"]).digest(),hashlib.sha256(deint["bff"]).digest())
            results={k:probe(p) for k,p in paths.items()}
            self.assertEqual([results[k]["stream_field_order"] for k in ("prog","tff","bff")],
                             ["progressive","tb","bt"])
            self.assertEqual([results[k]["flags"] for k in ("prog","tff","bff")],
                             [["progressive"]*8,["top_first"]*8,["bottom_first"]*8])
            self.assertEqual(compare(results["tff"],results["bff"])["overlap_mismatch_count"],8)
            for k,expected in (("prog",0),("tff",1),("bff",1)):
                proc=subprocess.run([sys.executable,"field_order_receipt.py",str(paths["prog"]),str(paths[k])],
                                    capture_output=True,text=True,timeout=30)
                self.assertEqual(proc.returncode,expected,proc.stderr)
            self.assertEqual(source,{k:p.read_bytes() for k,p in paths.items()})
