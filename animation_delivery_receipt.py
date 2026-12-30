"""Read-only opaque animation delivery check with explicit GIF timing policy."""
import argparse,hashlib,io,json,struct
from fractions import Fraction
from pathlib import Path
from animation_delay_receipt import compare,quantize_gif,quantize_gif_constrained

MAX_BYTES=16*1024*1024

def capture(path):
    from PIL import Image
    from gif_playback_receipt import observe
    from apng_playback_receipt import structure
    if not path.is_file():raise ValueError("local file required")
    with path.open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("file size bound")
    with Image.open(io.BytesIO(raw)) as im:
        fmt=im.format;w,h=im.size
        if fmt not in ("WEBP","GIF","PNG") or not 1<=w<=1024 or not 1<=h<=1024:
            raise ValueError("unsupported animation size or type")
        n=im.n_frames
        if not 2<=n<=256 or w*h*n>8*1024*1024:
            raise ValueError("animated frame roster bound")
        if fmt=="PNG":
            meta=structure(raw)
            if meta["default_separate"] or meta["played_frame_count"]!=n:raise ValueError("included APNG animation required")
            delays=[Fraction(t)*1000 for t in meta["delays_seconds"]]
            if any(d.denominator!=1 for d in delays):raise ValueError("fractional milliseconds outside profile")
            exact=[int(d) for d in delays]
        else:exact=None
        durations=[];hashes=[]
        for i in range(n):
            im.seek(i);im.load()
            with im.convert("RGBA") as rgba:
                if rgba.getchannel("A").getextrema()!=(255,255):raise ValueError("opaque playback required")
                hashes.append(hashlib.sha256(rgba.tobytes()).hexdigest())
            d=im.info.get("duration")
            if exact is not None:d=exact[i]
            if d is not None and (type(d) is not int or not 0<=d<=655350):
                raise ValueError("integer delay bound")
            durations.append(d)
    if fmt=="GIF":
        r=observe(raw)
        if [x["duration_ms"] for x in r["frames"]]!=durations or [x["visible_rgba_sha256"] for x in r["frames"]]!=hashes:
            raise ValueError("GIF capture disagrees")
    return {"format":fmt,"size":[w,h],"delays":durations,"hashes":hashes,"sha256":hashlib.sha256(raw).hexdigest()}

def review(a,b,pin,mode):
    if a["sha256"]!=pin:raise ValueError("approved source hash mismatch")
    if mode=="exact":wanted=a["delays"]
    elif mode in ("cumulative-gif","constrained-gif"):
        if b["format"]!="GIF":raise ValueError("GIF schedule requires GIF destination")
        wanted=quantize_gif_constrained(a["delays"]) if mode=="constrained-gif" else quantize_gif(a["delays"])
    else:raise ValueError("explicit timing policy required")
    timing=compare(wanted,b["delays"])
    actual=compare(a["delays"],b["delays"])
    pixels=a["size"]==b["size"] and a["hashes"]==b["hashes"]
    match=pixels and timing["matched"]
    status=0 if match else 2 if pixels and timing["state"]=="unavailable_delay" else 1
    return {"matched":match,"exit":status,"mode":mode,
            "pixel_roster_matches":pixels,"exact_source_delays_match":actual["matched"],
            "source_sha256":pin,"observed_sha256":b["sha256"],
            "approved_frames":len(a["hashes"]),"observed_frames":len(b["hashes"]),
            "expected_delays_ms":wanted,"observed_delays_ms":b["delays"],
            "source_boundary_review":actual,"policy_review":timing,
            "loops_compared":False,"wall_clock_compared":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("observed",type=Path)
    p.add_argument("--require-source-sha256",required=True)
    p.add_argument("--mode",required=True,choices=("exact","cumulative-gif","constrained-gif"));a=p.parse_args()
    try:r=review(capture(a.approved),capture(a.observed),a.require_source_sha256,a.mode)
    except (OSError,ValueError,TypeError,EOFError,struct.error,ImportError):p.exit(2,"animation delivery evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return r["exit"]
if __name__=="__main__":raise SystemExit(main())
