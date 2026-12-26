"""Compare first-video-stream field declarations and decoded frame flag sequences."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess

ORDERS={"progressive","tt","bb","tb","bt"}


def probe(path):
    path=Path(path).resolve()
    if not path.is_file():
        raise ValueError("expected a trusted local video file")
    proc=subprocess.run(["ffprobe","-v","error","-select_streams","v:0",
        "-show_entries","stream=field_order:frame=interlaced_frame,top_field_first",
        "-of","json",str(path)],capture_output=True,text=True,check=True,timeout=60)
    raw=json.loads(proc.stdout)
    streams=raw.get("streams",[])
    frames=raw.get("frames",[])
    if len(streams)!=1 or not isinstance(frames,list) or not 1<=len(frames)<=100000:
        raise ValueError("first video stream or bounded frame sequence unavailable")
    order=streams[0].get("field_order")
    if order not in ORDERS:
        raise ValueError("stream field order unavailable")
    flags=[]
    for frame in frames:
        interlaced=frame.get("interlaced_frame")
        if type(interlaced) is not int or interlaced not in (0,1):
            raise ValueError("decoded interlaced flag unavailable")
        if not interlaced:
            flags.append("progressive")
        else:
            top=frame.get("top_field_first")
            if type(top) is not int or top not in (0,1):
                raise ValueError("decoded field order unavailable")
            flags.append("top_first" if top else "bottom_first")
    return {"stream_field_order":order,"flags":flags}


def compare(before,after):
    a,b=before["flags"],after["flags"]
    mismatch=[i for i,(x,y) in enumerate(zip(a,b)) if x!=y]
    equal_order=before["stream_field_order"]==after["stream_field_order"]
    return {"scope":"first_video_stream","stream_field_order_matches":equal_order,
            "reference_field_order":before["stream_field_order"],
            "delivered_field_order":after["stream_field_order"],
            "reference_frame_count":len(a),"delivered_frame_count":len(b),
            "reference_flags":dict(Counter(a)),"delivered_flags":dict(Counter(b)),
            "overlap_mismatch_count":len(mismatch),"first_overlap_mismatch":mismatch[0] if mismatch else None,
            "matches":equal_order and len(a)==len(b) and not mismatch}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference",type=Path)
    p.add_argument("delivered",type=Path)
    args=p.parse_args()
    try:
        report=compare(probe(args.reference),probe(args.delivered))
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        p.exit(2,f"Cannot check field order: {exc}\n")
    print(json.dumps(report,indent=2))
    return int(not report["matches"])


if __name__=="__main__":
    raise SystemExit(main())
