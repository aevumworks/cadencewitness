import hashlib
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

from wav_cue_receipt import review,inventory


def chunk(tag,body):
    return tag+struct.pack("<I",len(body))+body+b"\0"*(len(body)%2)


def fixture(rate,cues):
    frames=rate//2
    pulse=struct.pack("<h",1000)
    data=b"\0\0"*100+pulse+b"\0\0"*(frames-101)
    body=b"WAVE"+chunk(b"fmt ",struct.pack("<HHIIHH",1,1,rate,2*rate,2,16))+chunk(b"data",data)
    if cues is not None:
        body+=chunk(b"cue ",struct.pack("<I",len(cues))+b"".join(
            struct.pack("<II4sIII",i,off,b"data",0,0,off) for i,off in cues))
    return b"RIFF"+struct.pack("<I",len(body))+body


class CueTests(unittest.TestCase):
    def test_same_pcm_separate_marker_contract(self):
        with tempfile.TemporaryDirectory() as t:
            a,b=Path(t)/"a.wav",Path(t)/"b.wav"
            a.write_bytes(fixture(8000,[(1,100),(2,500)]));pin=hashlib.sha256(a.read_bytes()).hexdigest()
            for cues,missing,changed in [([(1,100),(2,500)],[],[]),(None,[1,2],[]), ([(1,100),(2,501)],[],[2])]:
                b.write_bytes(fixture(8000,cues));r=review(a,b,pin)
                self.assertTrue(r["pcm_bytes_match"])
                self.assertEqual(r["matches"],not(missing or changed))
                self.assertEqual(r["missing_ids"],missing)
                self.assertEqual(r["changed_ids"],changed)
            with self.assertRaises(ValueError):review(a,b,"0"*64)
            for cues in [[(1,100),(1,200)],[(1,4000)]]:
                b.write_bytes(fixture(8000,cues))
                with self.assertRaises(ValueError):inventory(b)

    @unittest.skipUnless(shutil.which("ffmpeg"),"native ffmpeg")
    def test_native_stream_copy_loses_ordinary_cues(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            for rate in (8000,16000,48000):
                a=root/f"{rate}-a.wav";a.write_bytes(fixture(rate,[(1,100),(2,500)]))
                pin=hashlib.sha256(a.read_bytes()).hexdigest()
                for opt in ([],["-map_metadata","0"]):
                    b=root/f"{rate}-{len(opt)}.wav"
                    subprocess.run(["ffmpeg","-v","error","-i",str(a),"-c","copy",*opt,str(b)],check=True,timeout=20)
                    r=review(a,b,pin)
                    self.assertTrue(r["pcm_bytes_match"] and r["sample_shape_matches"])
                    self.assertEqual(r["missing_ids"],[1,2])
                    self.assertFalse(r["matches"])
                    self.assertEqual(hashlib.sha256(a.read_bytes()).hexdigest(),pin)
