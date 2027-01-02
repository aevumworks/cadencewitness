"""Admitted single-frame FFV1 tag restoration, verified before exclusive delivery."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from decoded_rgb_receipt import read, review

MAX_FILE=16*1024*1024


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def bounded(path):
    with Path(path).open("rb") as f:
        raw=f.read(MAX_FILE+1)
    if len(raw)>MAX_FILE:
        raise ValueError("input budget")
    return raw


def cmd(*args):
    return subprocess.run(list(map(str,args)),check=True,capture_output=True,timeout=35).stdout


def probe(path):
    raw=cmd("ffprobe","-v","error","-show_streams","-of","json",path)
    rows=json.loads(raw)["streams"]
    if len(rows)!=1 or rows[0]["codec_type"]!="video":
        raise ValueError("single video-only stream required")
    s=rows[0]
    if s["codec_name"]!="ffv1" or s["pix_fmt"]!="yuv444p":
        raise ValueError("admitted profile")
    return s


def frame(path,pix,size):
    # At most two frames: refuse a clip with multiple frames rather than
    # pretending a single-frame reference validates the whole clip.
    raw=cmd("ffmpeg","-v","error","-i",path,"-map","0:v:0","-frames:v","2",
            "-f","rawvideo","-pix_fmt",pix,"-")
    if len(raw)!=size:
        raise ValueError("single frame extent")
    return raw


def packet(path,stream):
    raw=cmd("ffprobe","-v","error","-select_streams","v:0","-show_packets",
            "-show_data_hash","sha256","-show_entries",
            "packet=pts,dts,duration,size,data_hash","-of","json",path)
    rows=json.loads(raw)["packets"]
    if len(rows)!=1 or not all(k in rows[0] for k in ("pts","dts","duration","size","data_hash")):
        raise ValueError("one fully declared packet required")
    return stream["time_base"],rows[0]


def validate(plan):
    keys={"source_sha256","rgb_sha256","yuv_sha256","width","height",
          "color_space","color_range","tolerance"}
    if type(plan) is not dict or set(plan)!=keys:
        raise ValueError("plan shape")
    for k in ("source_sha256","rgb_sha256","yuv_sha256"):
        v=plan[k]
        if type(v) is not str or len(v)!=64 or any(c not in "0123456789abcdef" for c in v):
            raise ValueError("digest")
    if (type(plan["width"]) is not int or type(plan["height"]) is not int or
        not 1<=plan["width"]<=2048 or not 1<=plan["height"]<=2048 or
        plan["color_space"] not in ("smpte170m","bt709") or
        plan["color_range"] not in ("tv","pc") or
        type(plan["tolerance"]) is not int or not 0<=plan["tolerance"]<=255):
        raise ValueError("approved profile")


def stage(plan,source,rgb,target):
    validate(plan)
    source,rgb,target=Path(source),Path(rgb),Path(target).absolute()
    if source.suffix!=".mkv" or target.suffix!=".mkv":
        raise ValueError("Matroska required")
    if digest(bounded(source))!=plan["source_sha256"]:
        raise ValueError("source pin")
    size=plan["width"]*plan["height"]*3
    expected=read(rgb,size)
    if digest(expected)!=plan["rgb_sha256"]:
        raise ValueError("RGB pin")
    s=probe(source)
    if (s["width"],s["height"])!=(plan["width"],plan["height"]):
        raise ValueError("source dimensions")
    original_packet=packet(source,s)
    original_yuv=frame(source,"yuv444p",size)
    if digest(original_yuv)!=plan["yuv_sha256"]:
        raise ValueError("approved YUV pin")
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        tmp=Path(folder)/"staged.mkv"
        cmd("ffmpeg","-y","-v","error","-i",source,"-map","0:v:0","-c","copy",
            "-colorspace",plan["color_space"],"-color_range",plan["color_range"],tmp)
        out=probe(tmp)
        if ((out["width"],out["height"])!=(plan["width"],plan["height"]) or
            out.get("color_space")!=plan["color_space"] or
            out.get("color_range")!=plan["color_range"]):
            raise ValueError("color declaration receipt")
        if packet(tmp,out)!=original_packet:
            raise ValueError("packet identity or timing changed")
        if frame(tmp,"yuv444p",size)!=original_yuv:
            raise ValueError("native sample changed")
        verdict=review(expected,frame(tmp,"rgb24",size),plan["tolerance"])
        if not verdict["accepted"] or digest(bounded(source))!=plan["source_sha256"] or digest(read(rgb,size))!=plan["rgb_sha256"]:
            raise ValueError("RGB receipt or source changed")
        h=digest(bounded(tmp))
        os.link(tmp,target)
    return dict(verdict,output_sha256=h,yuv_unchanged=True,packet_unchanged=True,
                color_space=plan["color_space"],color_range=plan["color_range"])


def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:
            raise ValueError("duplicate field")
        d[k]=v
    return d


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path);p.add_argument("source",type=Path)
    p.add_argument("rgb",type=Path);p.add_argument("target",type=Path)
    p.add_argument("--plan-sha256",required=True);a=p.parse_args()
    try:
        raw=bounded(a.plan)
        if digest(raw)!=a.plan_sha256:
            raise ValueError("plan pin")
        r=stage(json.loads(raw,object_pairs_hook=unique),a.source,a.rgb,a.target)
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError,RecursionError):
        print(json.dumps({"accepted":False,"error":"invalid evidence or delivery conflict"}));return 2
    print(json.dumps(r,sort_keys=True));return 0


if __name__=="__main__":
    raise SystemExit(main())
