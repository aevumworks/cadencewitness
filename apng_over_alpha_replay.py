"""Authored APNG SOURCE/OVER fixtures with independent alpha expectation."""
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib


def chunk(kind,data):
    return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data))


def fixture(bg,a,blend):
    if bg not in (0,255) or not 1<=a<=254 or blend not in (0,1):
        raise ValueError("fixture profile")
    def ctl(seq,w,x,b):return struct.pack(">IIIIIHHBB",seq,w,1,x,0,1,10,0,b)
    base=bytes([255 if bg else 0,0,0,bg])*2
    overlay=bytes([0,0,255,a])
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",2,1,8,6,0,0,0))
            +chunk(b"acTL",struct.pack(">II",2,1))+chunk(b"fcTL",ctl(0,2,0,0))
            +chunk(b"IDAT",zlib.compress(b"\0"+base))+chunk(b"fcTL",ctl(1,1,1,blend))
            +chunk(b"fdAT",struct.pack(">I",2)+zlib.compress(b"\0"+overlay))+chunk(b"IEND",b""))


def run(ffmpeg):
    from PIL import Image,__version__
    version=subprocess.check_output([ffmpeg,"-version"],text=True).splitlines()[0]
    rows=[]
    with tempfile.TemporaryDirectory() as folder:
        p=Path(folder)/"frame.png"
        for bg in (0,255):
            for a in (64,128,192):
                for blend in (0,1):
                    p.write_bytes(fixture(bg,a,blend))
                    with Image.open(p) as im:
                        if im.n_frames!=2:raise ValueError("native frame count")
                        frames=[]
                        for i in range(2):
                            im.seek(i);frames.append(im.convert("RGBA").tobytes())
                    ff=subprocess.check_output([ffmpeg,"-hide_banner","-loglevel","error","-ignore_loop","1",
                        "-i",str(p),"-fps_mode","passthrough","-f","rawvideo","-pix_fmt","rgba","-"])
                    if len(ff)!=16 or any(len(f)!=8 for f in frames):raise ValueError("native frame bytes")
                    base=[255 if bg else 0,0,0,bg]
                    # Alpha is independent of RGB transfer/gamma. With either
                    # transparent or opaque destination the exact result is a or 255.
                    expected_alpha=255 if blend and bg==255 else a
                    expected=[[bg,bg],[bg,expected_alpha]]
                    def alpha(raw):return list(raw[3::4])
                    rows.append(dict(bg=bg,overlay_alpha=a,blend=blend,expected_alpha=expected,
                                     pillow_alpha=[alpha(frames[0]),alpha(frames[1])],
                                     ffmpeg_alpha=[alpha(ff[:8]),alpha(ff[8:])],
                                     pillow_rgba_second=list(frames[1]),ffmpeg_rgba_second=list(ff[8:])))
    return dict(pillow=__version__,ffmpeg=version,cases=rows)


if __name__=="__main__":print(json.dumps(run(os.environ.get("FFMPEG","ffmpeg")),indent=2))
