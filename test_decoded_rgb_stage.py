from pathlib import Path
import copy
import itertools
import json
import shutil
import tempfile
import unittest

from decoded_rgb_stage import stage, digest, frame
from decoded_rgb_native import ff,SOURCE,TAGS,WIDTH,HEIGHT


class ColorStage(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"native tools required")
    def test_native_restoration(self):
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder);rgb=d/"source.rgb";rgb.write_bytes(SOURCE)
            count=0
            for matrix,rng in itertools.product(TAGS,("tv","pc")):
                base=d/"base.mkv"
                ff("-f","rawvideo","-pix_fmt","rgb24","-s",f"{WIDTH}x{HEIGHT}","-r","1","-i",rgb,
                   "-frames:v","1","-vf",f"scale=out_color_matrix={matrix}:out_range={rng},format=yuv444p",
                   "-c:v","ffv1","-colorspace",TAGS[matrix],"-color_range",rng,base)
                yuv=frame(base,"yuv444p",len(SOURCE))
                for other_matrix,other_range in itertools.product(TAGS,("tv","pc")):
                    if (matrix,rng)==(other_matrix,other_range):
                        continue
                    bad=d/"candidate.mkv";new=d/f"delivery-{count}.mkv"
                    ff("-i",base,"-map","0:v:0","-c","copy","-colorspace",TAGS[other_matrix],
                       "-color_range",other_range,bad)
                    original=bad.read_bytes()
                    plan=dict(source_sha256=digest(original),rgb_sha256=digest(SOURCE),
                              yuv_sha256=digest(yuv),width=WIDTH,height=HEIGHT,
                              color_space=TAGS[matrix],color_range=rng,tolerance=3)
                    r=stage(plan,bad,rgb,new)
                    self.assertTrue(r["accepted"])
                    self.assertEqual(bad.read_bytes(),original)
                    self.assertEqual(rgb.read_bytes(),SOURCE)
                    self.assertEqual(frame(new,"yuv444p",len(SOURCE)),yuv)
                    count+=1
            self.assertEqual(count,12)
            old=new.read_bytes()
            with self.assertRaises(FileExistsError):
                stage(plan,bad,rgb,new)
            self.assertEqual(old,new.read_bytes())
            for key in ("source_sha256","rgb_sha256","yuv_sha256"):
                invalid=copy.deepcopy(plan);invalid[key]="0"*64
                with self.assertRaises(ValueError):
                    stage(invalid,bad,rgb,d/"refused.mkv")
                self.assertFalse((d/"refused.mkv").exists())
            invalid=copy.deepcopy(plan)
            invalid["color_range"]="tv" if plan["color_range"]=="pc" else "pc"
            with self.assertRaises(ValueError):
                stage(invalid,bad,rgb,d/"wrong-declaration.mkv")
            self.assertFalse((d/"wrong-declaration.mkv").exists())
