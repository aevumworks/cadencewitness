"""Build fixed native APNG/decoded RGBA fixtures and an offline receipt replay."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED,ZipFile,ZipInfo

from PIL import Image,__version__
from apng_over_alpha_replay import fixture
from apng_alpha_receipt import review

ROOT=Path(__file__).resolve().parent

def encoded(obj):return (json.dumps(obj,sort_keys=True,indent=2)+"\n").encode("ascii")

def build(output,ffmpeg):
    files={n:(ROOT/n).read_bytes() for n in ("apng_alpha_receipt.py","apng_playback_receipt.py",
           "apng_alpha_stage.py","apng_alpha_kit_demo.py","LICENSE")}
    cases=[]
    version=subprocess.check_output([ffmpeg,"-version"],text=True).splitlines()[0]
    with tempfile.TemporaryDirectory() as folder:
        d=Path(folder)
        for bg in (0,255):
            for a in (64,128,192):
                for blend in (0,1):
                    name=f"bg{bg}-a{a}-b{blend}"
                    s=name+".png";p=d/s;source=fixture(bg,a,blend);p.write_bytes(source)
                    files[s]=source
                    with Image.open(io.BytesIO(source)) as im:
                        parts=[]
                        for n in range(im.n_frames):im.seek(n);parts.append(im.convert("RGBA").tobytes())
                    pil=b"".join(parts)
                    b=d/(name+"-ffmpeg.rgba")
                    subprocess.run([sys.executable,"-I","-S",str(ROOT/"apng_alpha_stage.py"),str(p),str(b),
                                    "--source-sha256",hashlib.sha256(source).hexdigest(),"--ffmpeg",ffmpeg],
                                   check=True,capture_output=True)
                    for method,data,want in (("pillow",pil,blend),("ffmpeg",b.read_bytes(),0)):
                        o=name+"-"+method+".rgba";files[o]=data
                        r=review(source,data)
                        if r["changed_alpha"]!=want:raise ValueError("unexpected source observation")
                        cases.append(dict(source=s,output=o,code=int(bool(want)),changed_alpha=want))
    files["README.txt"]=b"""APNG alpha receipt demo, Python 3.10+ stdlib only for replay.
Extract then run: python -I -S apng_alpha_kit_demo.py
12 original two-pixel APNGs with fully transparent/opaque background,
three partial overlay alpha levels and SOURCE/OVER modes.
Native Pillow and FFmpeg raw packed RGBA8 frame streams, 24 total.
All 12 FFmpeg outputs accepted, 6 Pillow SOURCE outputs accepted,
6 Pillow OVER alpha mismatches refused. No installed decoder needed
to replay actual fixed files. Manifest pins every file's SHA-256.
Optional native stage requires local FFmpeg, source SHA, new output path.
Alpha only; not RGB/color-managed playback, timing or full PNG validation.
"""
    files["manifest.json"]=encoded(dict(pillow=__version__,ffmpeg=version,cases=cases,
              sha256={n:hashlib.sha256(data).hexdigest() for n,data in sorted(files.items())}))
    with ZipFile(output,"w",compression=ZIP_DEFLATED,compresslevel=9) as z:
        for n,data in sorted(files.items()):
            info=ZipInfo(n,date_time=(1980,1,1,0,0,0));info.compress_type=ZIP_DEFLATED
            info.external_attr=0o100644<<16
            z.writestr(info,data,compress_type=ZIP_DEFLATED,compresslevel=9)

if __name__=="__main__":build(Path(sys.argv[1]),os.environ.get("FFMPEG","ffmpeg"))
