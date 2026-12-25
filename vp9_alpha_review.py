"""Review first-frame 8-bit alpha observations from two local VP9 decoders."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

MAX_PIXELS = 4096 * 2160
MAX_FILE_BYTES = 100 * 1024 * 1024


def inspect(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("need a small trusted local WebM file")
    src = str(path.resolve())
    data = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file",
        "-select_streams", "v", "-show_entries",
        "stream=codec_name,width,height,pix_fmt:stream_tags=alpha_mode:format=format_name",
        "-of", "json", src], timeout=30, stderr=subprocess.PIPE))
    streams = data.get("streams", [])
    if len(streams)!=1 or "webm" not in data.get("format",{}).get("format_name","").split(","):
        raise ValueError("need one video stream in a WebM/Matroska container")
    stream=streams[0]
    w,h=stream.get("width"),stream.get("height")
    if (stream.get("codec_name")!="vp9" or stream.get("pix_fmt") not in ("yuv420p","yuva420p")
            or not isinstance(w,int) or not isinstance(h,int)
            or min(w,h)<2 or w%2 or h%2 or w*h>MAX_PIXELS):
        raise ValueError("need bounded even-sized 8-bit 4:2:0 VP9")
    pixels=w*h
    planes={}
    for decoder in ("vp9","libvpx-vp9"):
        raw=subprocess.check_output([
            "ffmpeg","-v","error","-protocol_whitelist","file","-noautorotate",
            "-c:v",decoder,"-i",src,"-map","0:v:0","-an","-frames:v","1",
            "-pix_fmt","yuva420p","-f","rawvideo","pipe:1"],timeout=30,stderr=subprocess.PIPE)
        if len(raw)!=pixels*5//2:
            raise ValueError("unexpected first-frame byte count")
        # Under the explicitly requested planar 4:2:0 layout the alpha plane
        # follows full-resolution Y and two quarter-resolution chroma planes.
        a=raw[pixels*3//2:]
        planes[decoder]=(a,{"alpha_sha256":sha256(a).hexdigest(),
            "transparent_pixels":a.count(0),"opaque_pixels":a.count(255),
            "partial_alpha_pixels":pixels-a.count(0)-a.count(255)})
    return {"width":w,"height":h,"reported_pixel_format":stream["pix_fmt"],
            "reported_alpha_mode":stream.get("tags",{}).get("alpha_mode"),
            "first_frame_only":True,"same_observed_alpha":planes["vp9"][0]==planes["libvpx-vp9"][0],
            "different_alpha_pixels":sum(a!=b for a,b in zip(planes["vp9"][0],planes["libvpx-vp9"][0])),
            "decoders":{name:pair[1] for name,pair in planes.items()}}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("video",type=Path)
    args=p.parse_args(argv)
    try:
        result=inspect(args.video)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"review unavailable: {type(exc).__name__}",file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0 if result["same_observed_alpha"] else 1


if __name__=="__main__":
    raise SystemExit(main())
