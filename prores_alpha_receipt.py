"""Verify per-frame 8-bit alpha delivery in a local ProRes 4444 video."""
import argparse,hashlib,json,subprocess
from pathlib import Path

def source_alpha(raw,width,height):
    if type(width) is not int or type(height) is not int or not(1<=width*height<=9_000_000) or width<1 or height<1:
        raise ValueError("approved dimensions")
    if not raw or len(raw)%(width*height*4) or len(raw)>64*1024*1024:
        raise ValueError("bounded packed RGBA frames")
    return raw[3::4]

def compare(raw,observed,width,height,tolerance):
    expected=source_alpha(raw,width,height)
    if type(tolerance) is not int or not 0<=tolerance<=1:raise ValueError("explicit 0/1 alpha tolerance")
    size=width*height;n=len(expected)//size
    if observed is None:
        return {"match":False,"reason":"alpha_plane_absent","expected_frames":n}
    if len(observed)%size:raise ValueError("incomplete decoded alpha frame")
    count=len(observed)//size
    rows=[]
    for i in range(min(n,count)):
        start=i*size;stop=start+size
        mismatches=maximum=0
        for at in range(start,stop,65536):
            end=min(at+65536,stop)
            a=expected[at:end];b=observed[at:end]
            if a==b:continue
            for x,y in zip(a,b):
                error=abs(x-y)
                mismatches+=error>tolerance
                if error>maximum:maximum=error
        rows.append({"frame":i,"mismatched_pixels":mismatches,"max_error":maximum})
    return {"match":n==count and all(not r["mismatched_pixels"] for r in rows),
            "expected_frames":n,"observed_frames":count,
            "different_frames":[r["frame"] for r in rows if r["mismatched_pixels"]],"rows":rows}

def inspect(path,raw,width,height,tolerance):
    alpha=source_alpha(raw,width,height);n=len(alpha)//(width*height)
    probe=subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=codec_name,profile,pix_fmt,width,height","-of","json",str(path.resolve())],timeout=15)
    streams=json.loads(probe).get("streams",[])
    if len(streams)!=1:raise ValueError("video stream unavailable")
    s=streams[0]
    if s.get("codec_name")!="prores" or s.get("profile")!="4444":raise ValueError("ProRes 4444 only")
    if (s.get("width"),s.get("height"))!=(width,height):
        return {"match":False,"reason":"dimensions_differ","reported":s}
    pix=s.get("pix_fmt","")
    if pix.startswith("yuv444") and not pix.startswith("yuva"):
        result=compare(raw,None,width,height,tolerance)
    elif pix.startswith("yuva444"):
        cmd=["ffmpeg","-v","error","-i",str(path.resolve()),"-map","0:v:0","-vf","alphaextract","-pix_fmt","gray","-frames:v",str(n+1),"-f","rawvideo","-"]
        observed=subprocess.check_output(cmd,timeout=30)
        result=compare(raw,observed,width,height,tolerance)
    else:raise ValueError("unsupported reported alpha representation")
    return {**result,"reported":s}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved_rgba",type=Path);p.add_argument("delivered",type=Path)
    p.add_argument("--width",type=int,required=True);p.add_argument("--height",type=int,required=True)
    p.add_argument("--tolerance",type=int,choices=(0,1),required=True)
    p.add_argument("--require-source-sha256",required=True);a=p.parse_args()
    try:
        with a.approved_rgba.open("rb") as f:raw=f.read(64*1024*1024+1)
        if hashlib.sha256(raw).hexdigest()!=a.require_source_sha256:raise ValueError("approved source mismatch")
        r=inspect(a.delivered,raw,a.width,a.height,a.tolerance)
    except (ValueError,OSError,subprocess.SubprocessError):p.exit(2,"ProRes alpha evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["match"])
if __name__=="__main__":raise SystemExit(main())
