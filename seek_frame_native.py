"""Actual FFmpeg input/output seeks on silent, invented 10 fps clips."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

W,H=64,32
SIZE=W*H*3
INDEXES=[0,9,1,10,18,3,9,15,2,19,5,10]


def run(args,raw=None):
    p=subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-nostdin",*args],input=raw,capture_output=True,timeout=30)
    if p.returncode:raise RuntimeError(p.stderr.decode(errors="replace"))
    return p.stdout


def frame(index):
    # Six high-contrast binary cells; independently recover the frame label.
    return bytes(235 if (index>>(x//10))&1 else 20
                 for y in range(H) for x in range(W) for _ in range(3))


def identity(raw):
    if len(raw)!=SIZE:return None
    result=0
    for bit in range(6):
        idx=(H//2*W+bit*10+5)*3
        if raw[idx]>128:result|=1<<bit
    return result


def study():
    with tempfile.TemporaryDirectory(prefix="seek-frame-") as td:
        d=Path(td);src=d/"source.mp4";control=d/"ordinary.mp4";cut=d/"single-edit.mp4"
        def encode(path,ids):
            run(["-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r","10","-i","pipe:0","-an",
                 "-c:v","libx264","-profile:v","baseline","-pix_fmt","yuv420p","-g","10","-keyint_min","10","-sc_threshold","0","-bf","0",str(path)],
                b"".join(frame(i) for i in ids))
        encode(src,range(40));encode(control,range(5,25))
        run(["-ss","0.5","-i",str(src),"-t","2.0","-an","-c","copy",str(cut)])
        plan={str(i):{"request_tenths":idx,"expected_frame":5+idx} for i,idx in enumerate(INDEXES)}
        rows={}
        for name,p in (("ordinary",control),("single_edit",cut)):
            raw=run(["-i",str(p),"-an","-f","rawvideo","-pix_fmt","rgb24","pipe:1"])
            sequence=[identity(raw[i:i+SIZE]) for i in range(0,len(raw),SIZE)]
            observations={}
            for mode in ("input","output"):
                got={}
                for key,case in plan.items():
                    t=f'{case["request_tenths"]/10:.1f}'
                    pos=["-ss",t,"-i",str(p)] if mode=="input" else ["-i",str(p),"-ss",t]
                    raw=run([*pos,"-an","-frames:v","1","-f","rawvideo","-pix_fmt","rgb24","pipe:1"])
                    got[key]=identity(raw)
                observations[mode]=got
            rows[name]={"sequence":sequence,"observations":observations}
        return {"plan":plan,"expected_sequence":list(range(5,25)),"results":rows}


if __name__=="__main__":
    print(json.dumps(study(),sort_keys=True,indent=2))
