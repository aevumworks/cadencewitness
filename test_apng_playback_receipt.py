import importlib.util
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

from apng_playback_receipt import compare, inspect, structure


@unittest.skipUnless(importlib.util.find_spec("PIL"),"optional Pillow")
class APNGPlaybackTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        from PIL import Image
        self.colors=[(255,0,0),(0,255,0),(0,0,255),(255,255,0)]
        self.frames=[Image.new("RGB",(4,4),color) for color in self.colors]
        self.a=self.make("a",0,False)
        self.b=self.make("b",0,True)
        self.c=self.make("c",3,True)

    def make(self,name,base,separate,duration=100,loop=1):
        path=self.root/(name+".png")
        self.frames[base].save(path,save_all=True,append_images=self.frames[1:3],
                               default_image=separate,duration=duration,loop=loop)
        return path

    def test_separate_preview_and_played_scope(self):
        samples=[inspect(p) for p in (self.a,self.b,self.c)]
        self.assertEqual([x["indexed_images"] for x in samples],[3,3,3])
        self.assertEqual([x["played_frame_count"] for x in samples],[3,2,2])
        self.assertEqual([x["default_separate"] for x in samples],[False,True,True])
        self.assertEqual(samples[0]["played_rgba_sha256"][1:],samples[1]["played_rgba_sha256"])
        self.assertEqual(samples[1]["played_rgba_sha256"],samples[2]["played_rgba_sha256"])
        command=[sys.executable,str(Path(__file__).with_name("apng_playback_receipt.py"))]
        before={p:p.read_bytes() for p in (self.a,self.b,self.c)}
        for a,b,scope,code in ((self.a,self.b,"preview",0),(self.a,self.b,"playback",1),
                                (self.a,self.b,"both",1),(self.b,self.c,"preview",1),
                                (self.b,self.c,"playback",0),(self.b,self.c,"both",1)):
            run=subprocess.run(command+[str(a),str(b),"--scope",scope],capture_output=True,timeout=15)
            self.assertEqual(run.returncode,code,run.stderr)
        self.assertEqual({p:p.read_bytes() for p in before},before)
        self.assertFalse(compare(self.b,self.make("slow",0,True,200),"playback")["matches"])
        self.assertFalse(compare(self.b,self.make("loop",0,True,100,2),"playback")["matches"])

    @unittest.skipUnless(shutil.which("ffmpeg"),"optional native FFmpeg")
    def test_native_single_play_decoding(self):
        for path,expected in ((self.a,self.colors[:3]),(self.b,self.colors[1:3]),
                              (self.c,self.colors[1:3])):
            result=subprocess.run(["ffmpeg","-v","error","-ignore_loop","1","-i",str(path),
                                   "-fps_mode","passthrough","-f","rawvideo","-pix_fmt","rgb24","-"],
                                  capture_output=True,timeout=20)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(result.stderr,b"")
            self.assertEqual(result.stdout,b"".join(bytes(c)*16 for c in expected))

    def test_malformed_structure_is_unavailable(self):
        raw=self.b.read_bytes()
        # Mutate count with a repaired CRC, not merely a damaged checksum.
        def mutate(kind,new):
            pos=8
            while pos<len(raw):
                length,k=struct.unpack_from(">I4s",raw,pos)
                if k==kind:
                    data=new(raw[pos+8:pos+8+length])
                    return raw[:pos]+struct.pack(">I",len(data))+k+data+struct.pack(">I",zlib.crc32(k+data))+raw[pos+12+length:]
                pos+=12+length
            self.fail("fixture chunk missing")
        bad_count=mutate(b"acTL",lambda data:struct.pack(">I",3)+data[4:])
        bad_seq=mutate(b"fcTL",lambda data:struct.pack(">I",5)+data[4:])
        invalid=[bad_count,bad_seq,raw[:-1],raw+b"extra"]
        still=self.root/"still.png"
        self.frames[0].save(still)
        invalid.append(still.read_bytes())
        for data in invalid:
            with self.assertRaises(ValueError):
                structure(data)
