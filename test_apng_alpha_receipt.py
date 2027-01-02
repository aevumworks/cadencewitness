import hashlib
import json
import random
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zlib
from apng_alpha_receipt import alpha_tile,source_alpha,render_alpha,over,review
from apng_over_alpha_replay import fixture

ROOT=Path(__file__).resolve().parent

class AlphaReceipt(unittest.TestCase):
    def test_fixture_and_raw_controls(self):
        rows=json.loads((ROOT/"apng-over-alpha-observed.json").read_bytes())["cases"]
        for c in rows:
            source=fixture(c["bg"],c["overlay_alpha"],c["blend"])
            meta,frames=source_alpha(source)
            self.assertEqual([list(f) for f in frames],c["expected_alpha"])
            base=bytes([255 if c["bg"] else 0,0,0,c["bg"]])*2
            ff=base+bytes(c["ffmpeg_rgba_second"])
            pil=base+bytes(c["pillow_rgba_second"])
            self.assertTrue(review(source,ff)["accepted"])
            self.assertEqual(review(source,pil)["accepted"],c["blend"]==0)
        self.assertFalse(review(source,ff[:-1])["accepted"])

    def test_all_filters_and_disposal(self):
        # Two alpha scanlines [10,20] and [30,40], RGB filtered bytes arbitrary.
        for kind,delta in ((0,[30,40]),(1,[30,10]),(2,[20,20]),(3,[25,15]),(4,[20,10])):
            raw=bytes([0,0,0,0,10,0,0,0,20,kind,0,0,0,delta[0],0,0,0,delta[1]])
            self.assertEqual(alpha_tile(zlib.compress(raw),2,2),bytes([10,20,30,40]))
        f=[((2,1,0,0,0,0),bytes([255,255])),
           ((1,1,0,0,2,0),bytes([64])),
           ((1,1,1,0,1,0),bytes([128])),
           ((1,1,0,0,0,0),bytes([32]))]
        self.assertEqual(render_alpha(2,1,f),[bytes(x) for x in ([255,255],[64,255],[255,128],[32,0])])
        with self.assertRaises(ValueError):over(128,128)
        with self.assertRaises(ValueError):alpha_tile(zlib.compress(b"\0"*10),1,1)

    def test_cli_readonly(self):
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder);s=d/"source.png";r=d/"raw.rgba";raw=fixture(0,128,1)
            s.write_bytes(raw);r.write_bytes(bytes(12)+bytes([0,0,255,128]))
            pin=hashlib.sha256(raw).hexdigest()
            cmd=[sys.executable,"-I","-S",str(ROOT/"apng_alpha_receipt.py"),str(s),str(r),"--source-sha256",pin]
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            self.assertEqual(s.read_bytes(),raw)
            self.assertEqual(subprocess.run(cmd[:-1]+["0"*64],capture_output=True).returncode,2)

    def test_seeded_full_rgba_filter_roundtrips(self):
        rng=random.Random(302)
        for _ in range(200):
            w,h=rng.randint(1,8),rng.randint(1,8)
            previous=[0]*(w*4);filtered=bytearray();expected=bytearray()
            for y in range(h):
                row=[rng.randrange(256) for _ in previous]
                kind=rng.randrange(5);filtered.append(kind)
                for i,v in enumerate(row):
                    l=row[i-4] if i>=4 else 0
                    u=previous[i];c=previous[i-4] if i>=4 else 0
                    target=l+u-c
                    nearest=min((l,u,c),key=lambda x:abs(target-x))
                    prediction=[0,l,u,(l+u)//2,nearest][kind]
                    filtered.append((v-prediction)%256)
                expected.extend(row[3::4]);previous=row
            self.assertEqual(alpha_tile(zlib.compress(filtered),w,h),bytes(expected))
