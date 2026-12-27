"""Review reported decoded keyframe spacing against an approved presentation bound."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryFile

LIMIT=64*1024*1024
FRAME_LIMIT=100_000


def exact_ms(value):
    if not isinstance(value,str) or len(value)>64 or not re.fullmatch(r"[0-9]+(?:/[1-9][0-9]*|\.[0-9]+)?",value):
        raise ValueError("expected decimal or rational milliseconds")
    return Fraction(value)


def review(frames,time_base,duration_ms,max_gap_ms):
    if not isinstance(time_base,str) or not re.fullmatch(r"[1-9][0-9]{0,11}/[1-9][0-9]{0,11}",time_base):
        raise ValueError("invalid stream time base")
    if not isinstance(frames,list) or not 1<=len(frames)<=FRAME_LIMIT or duration_ms<=0 or max_gap_ms<=0:
        raise ValueError("invalid scope or limit")
    scale=Fraction(time_base)*1000
    pts=[];keys=[]
    for i,frame in enumerate(frames):
        if not isinstance(frame,dict) or type(frame.get("pts")) is not int or type(frame.get("key_frame")) is not int or frame["key_frame"] not in (0,1):
            raise ValueError("missing presentation or keyframe evidence")
        t=frame["pts"]*scale
        if pts and t<=pts[-1]:raise ValueError("strictly increasing presentation order required")
        pts.append(t)
        if frame["key_frame"]:keys.append(i)
    end=pts[0]+duration_ms
    if pts[-1]>=end:raise ValueError("declared end must exceed final frame PTS")
    key_times=[pts[i] for i in keys]
    gaps=[b-a for a,b in zip(key_times,key_times[1:]+[end])]
    maximum=max(gaps) if gaps else None
    first=bool(keys) and keys[0]==0
    return {"matches":first and maximum is not None and maximum<=max_gap_ms,
            "frames":len(pts),"reported_keyframes":len(keys),"first_frame_key":first,
            "max_keyframe_interval_ms":str(maximum) if maximum is not None else None,
            "maximum_allowed_ms":str(max_gap_ms),"declared_duration_ms":str(duration_ms),
            "first_pts_ms":str(pts[0]),"late_keyframe_intervals":sum(g>max_gap_ms for g in gaps)}


def file_hash(path):
    if path.is_symlink() or not path.is_file() or not 0<path.stat().st_size<=LIMIT:
        raise ValueError("expected bounded trusted ordinary video")
    digest=hashlib.sha256()
    total=0
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1<<20),b""):
            total+=len(block)
            if total>LIMIT:raise ValueError("video exceeds byte budget")
            digest.update(block)
    return digest.hexdigest()


def receipt(path,duration,max_gap,stream=0):
    if type(stream) is not int or not 0<=stream<=31:raise ValueError("unsupported stream ordinal")
    source_hash=file_hash(path)
    # ffprobe writes to a temporary stream, not an unbounded in-memory pipe.
    with TemporaryFile() as f:
        subprocess.run(["ffprobe","-v","error","-select_streams",f"v:{stream}",
                        "-show_streams","-show_frames","-show_entries","stream=time_base:frame=key_frame,pts",
                        "-of","json",str(path.resolve())],stdout=f,stderr=subprocess.DEVNULL,
                       timeout=45,check=True)
        f.seek(0)
        raw=f.read(12*1024*1024+1)
    if len(raw)>12*1024*1024:raise ValueError("probe exceeds byte budget")
    probe=json.loads(raw)
    streams=probe.get("streams",[])
    if len(streams)!=1 or file_hash(path)!=source_hash:raise ValueError("invalid or changed source")
    return {**review(probe.get("frames"),streams[0].get("time_base"),duration,max_gap),
            "source_sha256":source_hash,"video_stream_ordinal":stream}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("video",type=Path)
    p.add_argument("--duration-ms",required=True,type=exact_ms,help="independently declared duration relative to first frame PTS")
    p.add_argument("--max-gap-ms",required=True,type=exact_ms)
    p.add_argument("--video-stream",type=int,default=0)
    a=p.parse_args()
    try:r=receipt(a.video,a.duration_ms,a.max_gap_ms,a.video_stream)
    except (ValueError,TypeError,OSError,subprocess.SubprocessError,RecursionError):
        p.exit(2,"Keyframe spacing evidence unavailable\n")
    print(json.dumps(r,sort_keys=True))
    return int(not r["matches"])


if __name__=="__main__":raise SystemExit(main())
