"""Compare one MP4 H.264 sample-entry pasp with the extracted coding stream SAR."""
import argparse
from fractions import Fraction
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

from clean_aperture_receipt import boxes, one, MAX_MOOV
from mp4_layout_receipt import review as layout

MAX_INPUT=16*1024*1024


def ratio(n,d):
    if not n or not d:
        raise ValueError("positive aspect ratio required")
    return str(Fraction(n,d))


def container_moov(data):
    movie=one(data,(0,len(data)),b"moov")
    videos=[]
    for kind,s,e in boxes(data,*movie):
        if kind!=b"trak":
            continue
        media=one(data,(s,e),b"mdia")
        handler=one(data,media,b"hdlr")
        if handler[1]-handler[0]<12:
            raise ValueError("short handler")
        if data[handler[0]+8:handler[0]+12]==b"vide":
            videos.append(media)
    if len(videos)!=1:
        raise ValueError("one ordinary video track required")
    table=one(data,one(data,videos[0],b"minf"),b"stbl")
    start,end=one(data,table,b"stsd")
    if end-start<8 or data[start:start+4]!=b"\0"*4 or struct.unpack_from(">I",data,start+4)[0]!=1:
        raise ValueError("one visual sample entry required")
    entries=list(boxes(data,start+8,end))
    if len(entries)!=1 or entries[0][0]!=b"avc1":
        raise ValueError("one avc1 entry required")
    _,s,e=entries[0]
    if e-s<78:
        raise ValueError("short visual entry")
    w,h=struct.unpack_from(">HH",data,s+24)
    if not w or not h:
        raise ValueError("invalid sample-entry dimensions")
    children=list(boxes(data,s+78,e))
    pasp=[(a,b) for k,a,b in children if k==b"pasp"]
    if len(pasp)>1:
        raise ValueError("duplicate pasp declaration")
    sar=None
    if pasp:
        a,b=pasp[0]
        if b-a!=8:
            raise ValueError("invalid pasp declaration")
        sar=ratio(*struct.unpack_from(">II",data,a))
    return {"width":w,"height":h,"pasp":sar}


def stamp(st):
    return st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_dev,st.st_ino


def decoded_frame_review(frames, container):
    if type(frames) is not list or not 1<=len(frames)<=100000:
        raise ValueError("bounded decoded frame roster required")
    count=0; spans=[]; total_spans=0; prev=-2
    for i,frame in enumerate(frames):
        if type(frame) is not dict or any(type(frame.get(k)) is not int or frame[k]<=0 for k in ("width","height")):
            raise ValueError("frame geometry unavailable")
        sar=frame.get("sample_aspect_ratio","")
        if type(sar) is not str or not re.fullmatch(r"[1-9][0-9]{0,8}:[1-9][0-9]{0,8}",sar):
            raise ValueError("frame SAR unavailable")
        actual=ratio(*(int(x) for x in sar.split(":")))
        if (frame["width"],frame["height"],actual)!=(container["width"],container["height"],container["pasp"]):
            count+=1
            if i!=prev+1:
                total_spans+=1
                if len(spans)<16:
                    spans.append([i,i])
            elif total_spans<=16:
                spans[-1][1]=i
            prev=i
    return {"decoded_frame_count":len(frames),"mismatched_frames":count,
            "first_mismatch_spans":spans,"span_count":total_spans}


def observe(path, *, require_frames=False):
    path=Path(path).resolve(strict=True)
    before=stamp(path.stat())
    if not path.is_file() or not 1<=before[0]<=MAX_INPUT:
        raise ValueError("small trusted MP4 required")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise ValueError("native tools unavailable")
    fields=layout(path)
    size=fields["movie_end"]-fields["movie_offset"]
    if size>MAX_MOOV:
        raise ValueError("movie box budget")
    with path.open("rb") as f:
        if stamp(os.fstat(f.fileno()))!=before:
            raise ValueError("source changed")
        f.seek(fields["movie_offset"]); raw=f.read(size)
        if len(raw)!=size or stamp(os.fstat(f.fileno()))!=before:
            raise ValueError("source changed")
    container=container_moov(raw)
    with tempfile.TemporaryDirectory(prefix="h264-aspect-") as tmp:
        elementary=Path(tmp)/"fixture.h264"
        subprocess.run(["ffmpeg","-nostdin","-v","error","-protocol_whitelist","file,pipe",
                        "-f","mov","-enable_drefs","0","-i",str(path),
                        "-map","0:v:0","-c","copy","-bsf:v","h264_mp4toannexb",
                        "-f","h264",str(elementary)],check=True,capture_output=True,timeout=30)
        if not 1<=elementary.stat().st_size<=32*1024*1024:
            raise ValueError("elementary stream budget")
        data=json.loads(subprocess.check_output(["ffprobe","-v","error","-f","h264",
                         "-show_entries","stream=width,height,sample_aspect_ratio",
                         "-of","json",str(elementary)],timeout=20))
        frame_result=None
        if require_frames:
            if container["pasp"] is None:
                raise ValueError("explicit container pasp required")
            observed=subprocess.run(["ffprobe","-v","error","-f","h264","-select_streams","v:0",
                        "-show_frames","-show_entries","frame=width,height,sample_aspect_ratio",
                        "-of","json",str(elementary)],check=True,capture_output=True,timeout=30)
            if observed.stderr or len(observed.stdout)>16*1024*1024:
                raise ValueError("decoded frame evidence unavailable")
            frame_result=decoded_frame_review(json.loads(observed.stdout).get("frames"),container)
    if stamp(path.stat())!=before:
        raise ValueError("source changed")
    streams=data.get("streams",[])
    if len(streams)!=1:
        raise ValueError("expected one elementary stream")
    stream=streams[0]; sar=stream.get("sample_aspect_ratio","")
    if type(sar) is not str or not re.fullmatch(r"[1-9][0-9]{0,8}:[1-9][0-9]{0,8}",sar):
        raise ValueError("elementary stream SAR unavailable")
    aspect=ratio(*(int(x) for x in sar.split(":")))
    dims_equal=(stream.get("width"),stream.get("height"))==(container["width"],container["height"])
    if container["pasp"] is None:
        raise ValueError("explicit container pasp required")
    result={"scope":"selected_avc1_pasp_vs_ffprobe_extracted_h264_stream",
            "matched":container["pasp"]==aspect and dims_equal,
            "container":container,"elementary_sar":aspect,
            "elementary_width":stream.get("width"),"elementary_height":stream.get("height")}
    if frame_result is not None:
        result["decoded_frame_review"]=frame_result
        result["matched"]=result["matched"] and frame_result["mismatched_frames"]==0
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mp4",type=Path)
    p.add_argument("--require-frames",action="store_true",help="also check every reported decoded elementary frame")
    a=p.parse_args()
    try:r=observe(a.mp4,require_frames=a.require_frames)
    except (ValueError,OSError,struct.error,subprocess.SubprocessError,KeyError,TypeError):
        p.exit(2,"H.264 aspect-layer evidence unavailable\n")
    print(json.dumps(r,sort_keys=True))
    return int(not r["matched"])


if __name__=="__main__":
    raise SystemExit(main())
