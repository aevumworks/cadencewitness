"""Exact integral alpha-only receipt for a bounded RGBA8 APNG profile."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import zlib

sys.path.insert(0,str(Path(__file__).resolve().parent))
from apng_playback_receipt import structure,MAX_BYTES

MAX_PIXELS=8*1024*1024


def paeth(a,b,c):
    p=a+b-c;pa,pb,pc=abs(p-a),abs(p-b),abs(p-c)
    return a if pa<=pb and pa<=pc else b if pb<=pc else c


def alpha_tile(payload,w,h):
    decoder=zlib.decompressobj()
    stride=1+4*w;limit=stride*h
    raw=decoder.decompress(payload,limit+1)
    if len(raw)!=limit or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
        raise ValueError("PNG scanline evidence")
    previous=bytearray(w);result=bytearray()
    for y in range(h):
        kind=raw[y*stride];current=bytearray(w)
        if kind not in range(5):raise ValueError("PNG filter")
        for x in range(w):
            left=current[x-1] if x else 0
            up=previous[x];upper_left=previous[x-1] if x else 0
            predictor=(0,left,up,(left+up)//2,paeth(left,up,upper_left))[kind]
            current[x]=(raw[y*stride+4*x+4]+predictor)&255
        result.extend(current);previous=current
    return bytes(result)


def over(src,dst):
    numerator=src*255+dst*(255-src)
    result,remainder=divmod(numerator,255)
    if remainder:raise ValueError("non-integral OVER alpha outside exact profile")
    return result


def render_alpha(width,height,frames):
    canvas=bytearray(width*height)
    results=[]
    for (w,h,x,y,dispose,blend),tile in frames:
        old=canvas[:] if dispose==2 else None
        for row in range(h):
            for col in range(w):
                i=(y+row)*width+x+col;s=tile[row*w+col]
                canvas[i]=over(s,canvas[i]) if blend else s
        results.append(bytes(canvas))
        if dispose==1:
            for row in range(h):
                start=(y+row)*width+x
                canvas[start:start+w]=b"\0"*w
        elif dispose==2:canvas=old
    return results


def source_alpha(raw):
    meta=structure(raw)
    width,height=meta["size"]
    if raw[24:26]!=b"\x08\x06" or meta["default_separate"]:
        raise ValueError("RGBA8 with included initial frame required")
    if width*height*meta["played_frame_count"]>MAX_PIXELS:
        raise ValueError("decoded pixel budget")
    pos=8;frames=[];control=None;payload=bytearray()
    while pos<len(raw):
        n,kind=struct.unpack_from(">I4s",raw,pos)
        data=raw[pos+8:pos+8+n];pos+=12+n
        if kind==b"fcTL":
            if control is not None:
                frames.append((control,alpha_tile(payload,control[0],control[1])))
            _,w,h,x,y,_,_,dispose,blend=struct.unpack(">IIIIIHHBB",data)
            control=(w,h,x,y,dispose,blend);payload=bytearray()
        elif kind==b"IDAT":payload.extend(data)
        elif kind==b"fdAT":payload.extend(data[4:])
        elif kind==b"IEND":
            if control is None:raise ValueError("no frame")
            frames.append((control,alpha_tile(payload,control[0],control[1])))
        elif kind not in (b"IHDR",b"acTL"):
            # Narrow structural profile: no optional chunks are interpreted.
            raise ValueError("additional PNG chunks outside profile")
    return meta,render_alpha(width,height,frames)


def review(raw,delivered):
    meta,frames=source_alpha(raw)
    expected_size=4*meta["size"][0]*meta["size"][1]*len(frames)
    if len(delivered)!=expected_size:
        return dict(accepted=False,expected_rgba_bytes=expected_size,actual_rgba_bytes=len(delivered),changed_alpha=None)
    alpha=delivered[3::4];expected=b"".join(frames)
    changed=sum(a!=b for a,b in zip(alpha,expected))
    return dict(accepted=not changed,frames=len(frames),expected_rgba_bytes=expected_size,
                actual_rgba_bytes=len(delivered),changed_alpha=changed)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source");p.add_argument("rgba");p.add_argument("--source-sha256",required=True)
    a=p.parse_args()
    try:
        with Path(a.source).open("rb") as f:raw=f.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES or hashlib.sha256(raw).hexdigest()!=a.source_sha256:raise ValueError("source pin")
        with Path(a.rgba).open("rb") as f:delivered=f.read(MAX_PIXELS*4+1)
        result=review(raw,delivered)
    except (OSError,ValueError,TypeError,KeyError,struct.error,zlib.error,RecursionError):
        print(json.dumps({"accepted":False,"error":"unsupported or invalid evidence"}));return 2
    print(json.dumps(result,sort_keys=True));return int(not result["accepted"])

if __name__=="__main__":raise SystemExit(main())
