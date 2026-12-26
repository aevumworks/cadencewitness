"""Locate a frame in a declared continuous presentation interval; identify source bytes."""
import argparse
from bisect import bisect_right
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import subprocess

from ffprobe_timestamps import probe


def exact_ms(value):
    if not isinstance(value,str) or len(value)>64 or not re.fullmatch(r"-?[0-9]+(?:/[1-9][0-9]*|\.[0-9]+)?",value):
        raise ValueError("expected exact decimal or rational milliseconds")
    return Fraction(value)


def locate(times, elapsed, duration):
    """Explicitly assume frame display from PTS to next PTS (last to declared end)."""
    if not times or len(times)>100_000 or any(b<=a for a,b in zip(times,times[1:])):
        raise ValueError("require unique strictly increasing presentation timestamps")
    if duration<=times[-1]-times[0] or not 0<=elapsed<duration:
        raise ValueError("timestamp or final interval outside declared scope")
    origin=times[0]
    target=origin+elapsed
    i=bisect_right(times,target)-1
    end=times[i+1] if i+1<len(times) else origin+duration
    return {"frame_ordinal":i,"frame_pts_ms":str(times[i]),"frame_exclusive_end_ms":str(end),
            "first_pts_ms":str(origin),"declared_duration_ms":str(duration),
            "requested_elapsed_ms":str(elapsed)}


def receipt(path, elapsed, duration, video_stream=0):
    if not path.is_file() or path.stat().st_size>64*1024*1024:
        raise ValueError("expected small trusted local video")
    # Hash before and after the probe: reject ordinary concurrent changes.
    def digest():
        h=hashlib.sha256()
        with path.open("rb") as f:
            for block in iter(lambda:f.read(1024*1024),b""):
                h.update(block)
        return h.hexdigest()
    before=digest()
    times=probe(path,video_stream)
    if digest()!=before:
        raise ValueError("source changed during review")
    return {"source_sha256":before,"video_stream_ordinal":video_stream,**locate(times,elapsed,duration)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("video",type=Path)
    p.add_argument("--elapsed-ms",required=True,type=exact_ms)
    p.add_argument("--duration-ms",required=True,type=exact_ms,help="independently declared end relative to first PTS")
    p.add_argument("--video-stream",default=0,type=int)
    a=p.parse_args()
    try:
        result=receipt(a.video,a.elapsed_ms,a.duration_ms,a.video_stream)
    except (OSError,ValueError,TypeError,subprocess.CalledProcessError):
        p.exit(2,"Frame location unavailable\n")
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
