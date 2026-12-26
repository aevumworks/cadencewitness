"""Compare APNG fallback and decoded played-frame evidence separately."""
import argparse
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import struct
import zlib

SIGNATURE=b"\x89PNG\r\n\x1a\n"
MAX_BYTES=32*1024*1024


def structure(raw):
    """Bounded control-chunk walk, not a general PNG validator."""
    if not raw.startswith(SIGNATURE) or len(raw)>MAX_BYTES:
        raise ValueError("expected bounded PNG bytes")
    pos=8
    count=0
    size=None
    declared=None
    controls=[]
    separate=None
    idat=False
    frame_data=False
    sequence=0
    while pos<len(raw):
        count+=1
        if count>100000 or len(raw)-pos<12:
            raise ValueError("chunk limit or truncated chunk")
        length,kind=struct.unpack_from(">I4s",raw,pos)
        start=pos+8;end=start+length
        if end+4>len(raw):
            raise ValueError("truncated payload")
        data=raw[start:end]
        if zlib.crc32(kind+data)!=struct.unpack_from(">I",raw,end)[0]:
            raise ValueError("invalid chunk CRC")
        pos=end+4
        if kind==b"IHDR":
            if size is not None or count!=1 or length!=13:
                raise ValueError("unexpected IHDR")
            w,h,depth,color,compression,filtering,interlace=struct.unpack(">IIBBBBB",data)
            if not (1<=w<=1024 and 1<=h<=1024 and depth==8 and color in (2,6)
                    and compression==filtering==interlace==0):
                raise ValueError("requires bounded noninterlaced 8-bit RGB/RGBA")
            size=(w,h)
        elif size is None:
            raise ValueError("missing IHDR")
        elif kind==b"acTL":
            if declared is not None or idat or controls or length!=8:
                raise ValueError("unexpected animation control")
            frames,plays=struct.unpack(">II",data)
            if not 1<=frames<=256 or (frames+1)*size[0]*size[1]>32*1024*1024:
                raise ValueError("decoded frame budget exceeded")
            declared=(frames,plays)
        elif kind==b"fcTL":
            if declared is None or length!=26 or (controls and not frame_data):
                raise ValueError("unexpected frame control")
            seq,w,h,x,y,num,den,dispose,blend=struct.unpack(">IIIIIHHBB",data)
            if (seq!=sequence or not 1<=w<=size[0] or not 1<=h<=size[1]
                    or x+w>size[0] or y+h>size[1] or dispose>2 or blend>1):
                raise ValueError("invalid frame control")
            sequence+=1
            if not controls:
                separate=idat
                if not separate and (w,h,x,y)!=(*size,0,0):
                    raise ValueError("included default frame must cover canvas")
            controls.append(str(Fraction(num,den or 100)))
            if len(controls)>declared[0]:
                raise ValueError("too many frame controls")
            frame_data=False
        elif kind==b"IDAT":
            if declared is None or len(controls)>1 or (controls and separate):
                raise ValueError("unexpected default image data")
            idat=True
            if controls:
                frame_data=True
        elif kind==b"fdAT":
            if not idat or not controls or length<4 or (len(controls)==1 and not separate):
                raise ValueError("unexpected animation frame data")
            if struct.unpack_from(">I",data)[0]!=sequence:
                raise ValueError("invalid animation sequence number")
            sequence+=1
            frame_data=True
        elif kind==b"IEND":
            if (length or pos!=len(raw) or declared is None or not idat or not frame_data
                    or len(controls)!=declared[0]):
                raise ValueError("incomplete animation controls")
            return {"size":list(size),"default_separate":separate,
                    "played_frame_count":declared[0],"plays":declared[1],"delays_seconds":controls}
    raise ValueError("missing IEND")


def inspect(path):
    from PIL import Image, __version__
    if not path.is_file():
        raise ValueError("expected an ordinary local file")
    with path.open("rb") as stream:
        raw=stream.read(MAX_BYTES+1)
    meta=structure(raw)
    with Image.open(io.BytesIO(raw)) as im:
        expected=meta["played_frame_count"]+int(meta["default_separate"])
        if (im.format!="PNG" or list(im.size)!=meta["size"] or im.n_frames!=expected
                or bool(im.info.get("default_image",False))!=meta["default_separate"]
                or im.info.get("loop")!=meta["plays"]):
            raise ValueError("Pillow index and animation controls disagree")
        digests=[]
        for i in range(expected):
            im.seek(i)
            digests.append(hashlib.sha256(im.convert("RGBA").tobytes()).hexdigest())
    return {**meta,"pillow":__version__,"indexed_images":expected,
            "fallback_rgba_sha256":digests[0],
            "played_rgba_sha256":digests[int(meta["default_separate"]):]}


def compare(before,after,scope):
    if scope not in ("preview","playback","both"):
        raise ValueError("choose explicit comparison scope")
    a,b=inspect(before),inspect(after)
    preview=all(a[k]==b[k] for k in ("size","fallback_rgba_sha256"))
    playback=all(a[k]==b[k] for k in ("size","played_frame_count","plays",
                                       "delays_seconds","played_rgba_sha256"))
    return {"scope":scope,"matches":preview if scope=="preview" else playback if scope=="playback"
            else preview and playback,"preview_matches":preview,"playback_matches":playback,
            "before":a,"after":b}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("before",type=Path);p.add_argument("after",type=Path)
    p.add_argument("--scope",choices=("preview","playback","both"),required=True)
    a=p.parse_args()
    try:r=compare(a.before,a.after,a.scope)
    except (ImportError,OSError,ValueError,TypeError,IndexError) as exc:
        p.exit(2,f"APNG review unavailable: {type(exc).__name__}\n")
    print(json.dumps(r,sort_keys=True,indent=2))
    return int(not r["matches"])


if __name__=="__main__":raise SystemExit(main())
