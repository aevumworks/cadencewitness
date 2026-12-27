"""Compare bounded GIFs by composited visible RGBA, duration and loop declaration."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import struct

from gif_loop_receipt import inspect


def visible_rgba(raw):
    """GIF transparency is binary. Ignore RGB only beneath fully transparent pixels."""
    if len(raw)%4:
        raise ValueError("invalid RGBA length")
    data=bytearray(raw)
    for i in range(0,len(data),4):
        if data[i+3] not in (0,255):
            raise ValueError("expected binary GIF transparency")
        if data[i+3]==0:
            data[i:i+3]=b"\0\0\0"
    return bytes(data)


def observe(raw):
    from PIL import Image
    if len(raw)>16*1024*1024:
        raise ValueError("GIF byte budget exceeded")
    inventory=inspect(raw,bounded_canvas=True)
    width,height=struct.unpack_from("<HH",raw,6)
    count=inventory["image_descriptors"]
    if not (1<=width<=1024 and 1<=height<=1024 and 1<=count<=256
            and width*height*count<=8*1024*1024):
        raise ValueError("GIF decoded frame budget exceeded")
    frames=[]
    with Image.open(io.BytesIO(raw)) as image:
        if image.format!="GIF" or image.size!=(width,height) or image.n_frames!=count:
            raise ValueError("native decoder inventory disagrees")
        if image.info.get("loop")!=inventory["loop_count"]:
            raise ValueError("native decoder loop declaration disagrees")
        for ordinal in range(count):
            image.seek(ordinal)
            duration=image.info.get("duration")
            if duration is not None and (type(duration)is not int or duration<0):
                raise ValueError("invalid native frame duration")
            rgba=visible_rgba(image.convert("RGBA").tobytes())
            if len(rgba)!=width*height*4:
                raise ValueError("unexpected decoded frame size")
            frames.append({"duration_ms":duration,"visible_rgba_sha256":hashlib.sha256(rgba).hexdigest()})
    return {"size":[width,height],"loop_count":inventory["loop_count"],"frames":frames}


def compare(a,b):
    different=[]
    for i in range(max(len(a["frames"]),len(b["frames"]))):
        x=a["frames"][i] if i<len(a["frames"]) else None
        y=b["frames"][i] if i<len(b["frames"]) else None
        if x!=y:
            different.append({"frame":i+1,"fields":["missing" if y is None else "extra"] if x is None or y is None
                              else [k for k in x if y[k]!=x[k]]})
    return {"matches":not different and a["size"]==b["size"] and a["loop_count"]==b["loop_count"],
            "size_matches":a["size"]==b["size"],"loop_matches":a["loop_count"]==b["loop_count"],
            "reference_count":len(a["frames"]),"candidate_count":len(b["frames"]),
            "frame_differences":different}


def read(path):
    if not path.is_file():
        raise ValueError("expected local regular file")
    with path.open("rb") as stream:
        return observe(stream.read(16*1024*1024+1))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference",type=Path)
    parser.add_argument("candidate",type=Path)
    args=parser.parse_args()
    try:
        result=compare(read(args.reference),read(args.candidate))
    except (OSError,ValueError,EOFError,TypeError,struct.error,ImportError):
        parser.exit(2,"GIF playback evidence unavailable\n")
    print(json.dumps(result,indent=2))
    raise SystemExit(int(not result["matches"]))
