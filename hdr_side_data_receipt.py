"""Compare selected ffprobe-reported HDR frame declarations, not tone mapping."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryFile
from keyframe_gap_receipt import file_hash

FIELDS=("mastering","content_light")
NAMES={"Mastering display metadata":"mastering","Content light level metadata":"content_light"}
COORDS=("red_x","red_y","green_x","green_y","blue_x","blue_y","white_point_x","white_point_y")
FRAME_LIMIT=8192


def rational(value):
    if not isinstance(value,str) or not re.fullmatch(r"[0-9]{1,12}(?:/[1-9][0-9]{0,11})?",value):
        raise ValueError("expected exact nonnegative rational")
    return Fraction(value)


def declarations(rows):
    if not isinstance(rows,list):raise ValueError("side data list required")
    result={k:None for k in FIELDS};seen=set()
    for row in rows:
        if not isinstance(row,dict):raise ValueError("invalid frame side data")
        field=NAMES.get(row.get("side_data_type"))
        if field is None:continue
        if field in seen:raise ValueError("duplicate selected HDR side data")
        seen.add(field)
        if field=="mastering":
            keys=COORDS+("min_luminance","max_luminance")
            values={k:rational(row.get(k)) for k in keys}
            if any(values[k]>1 for k in COORDS) or not 0<values["max_luminance"]<=100000 or values["min_luminance"]>values["max_luminance"]:
                raise ValueError("unsupported mastering declaration")
            result[field]={k:str(values[k]) for k in keys}
        else:
            keys=("max_content","max_average")
            values={k:row.get(k) for k in keys}
            if any(type(v) is not int or not 0<=v<=65535 for v in values.values()):
                raise ValueError("invalid light level declaration")
            # Zero declares no available light-level information. Do not
            # treat it as independently verified zero-nit content.
            if all(values.values()):result[field]=values
    return result


def projection(raw):
    streams=raw.get("streams");frames=raw.get("frames")
    if not isinstance(streams,list) or len(streams)!=1 or not isinstance(frames,list) or not 1<=len(frames)<=FRAME_LIMIT:
        raise ValueError("bounded stream and frame sequence required")
    time_base=rational(streams[0].get("time_base"))
    if time_base<=0:raise ValueError("positive time base required")
    pts=[];metadata=[]
    for frame in frames:
        if not isinstance(frame,dict) or type(frame.get("best_effort_timestamp")) is not int:
            raise ValueError("reported decoded presentation timestamp required")
        t=frame["best_effort_timestamp"]*time_base
        if pts and t<=pts[-1]:raise ValueError("strictly increasing frame timestamps required")
        pts.append(t)
        metadata.append(declarations(frame.get("side_data_list",[])))
    return pts,metadata


def probe(path,stream=0):
    if type(stream) is not int or not 0<=stream<=31:raise ValueError("video stream ordinal")
    pin=file_hash(path)
    with TemporaryFile() as f:
        subprocess.run(["ffprobe","-v","error","-select_streams",f"v:{stream}",
                        "-show_streams","-show_frames","-show_entries",
                        "stream=time_base:frame=best_effort_timestamp:frame_side_data",
                        "-of","json",str(path.resolve())],stdout=f,stderr=subprocess.DEVNULL,timeout=45,check=True)
        f.seek(0);data=f.read(12*1024*1024+1)
    if len(data)>12*1024*1024 or file_hash(path)!=pin:raise ValueError("probe budget or changed input")
    return projection(json.loads(data)),pin


def compare(before,after,fields):
    if not fields or len(set(fields))!=len(fields) or set(fields)-set(FIELDS):raise ValueError("distinct selected fields required")
    pts_a,meta_a=before;pts_b,meta_b=after
    result={"scope":"reported_hdr_frame_side_data","timeline_matches":pts_a==pts_b,
            "reference_frames":len(pts_a),"delivered_frames":len(pts_b),"fields":{}}
    if pts_a!=pts_b:
        result.update(matches=False,unavailable=False);return result
    for field in fields:
        changed=[];unknown=0
        for i,(a,b) in enumerate(zip(meta_a,meta_b)):
            left,right=a[field],b[field]
            if left is None:unknown+=1
            elif right!=left:changed.append((i,left,right))
        first=None if not changed else {"frame_index":changed[0][0],"pts_seconds":str(pts_a[changed[0][0]]),
            "reference":changed[0][1],"delivered":changed[0][2]}
        result["fields"][field]={"differences":len(changed),"reference_unknown":unknown,"first_difference":first}
    difference=any(x["differences"] for x in result["fields"].values())
    unknown=any(x["reference_unknown"] for x in result["fields"].values())
    result.update(matches=not (difference or unknown),unavailable=not difference and unknown)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("received",type=Path)
    p.add_argument("--field",action="append",choices=FIELDS,required=True)
    p.add_argument("--video-stream",type=int,default=0)
    p.add_argument("--require-approved-sha256")
    a=p.parse_args()
    try:
        before,pin=probe(a.approved,a.video_stream)
        if a.require_approved_sha256 is not None and a.require_approved_sha256!=pin:raise ValueError("approved pin mismatch")
        after,other=probe(a.received,a.video_stream)
        r={**compare(before,after,a.field),"approved_sha256":pin,"received_sha256":other}
    except (OSError,ValueError,TypeError,subprocess.SubprocessError,RecursionError):
        p.exit(2,"HDR side-data evidence unavailable\n")
    print(json.dumps(r,sort_keys=True))
    return 2 if r["unavailable"] else int(not r["matches"])


if __name__=="__main__":raise SystemExit(main())
