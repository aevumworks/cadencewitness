"""Verify that ordered detected cuts become a complete half-open frame partition."""
import argparse
import hashlib
import json
from pathlib import Path

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate plan key")
        out[k]=v
    return out

def partition(total,cuts):
    if type(total) is not int or not 1<=total<=10**12 or type(cuts) is not list or len(cuts)>100000:
        raise ValueError("bounded frame extent and internal cuts")
    if any(type(x) is not int or not 0<x<total for x in cuts) or cuts!=sorted(set(cuts)):
        raise ValueError("strictly increasing interior frame boundaries")
    points=[0,*cuts,total]
    return [list(x) for x in zip(points,points[1:])]

def review(plan,observed):
    total=plan["total_frames"];expected=partition(total,plan["cuts"])
    if type(observed) is not list or len(observed)>100001:
        raise ValueError("ordered half-open frame intervals")
    for interval in observed:
        if type(interval) is not list or len(interval)!=2 or any(type(x) is not int for x in interval) or not 0<=interval[0]<interval[1]<=total:
            raise ValueError("interval outside frame source")
    union=0;end=0;overlap=0
    for a,b in sorted(observed):
        covered=max(0,b-max(a,end))
        union+=covered;overlap+=b-a-covered;end=max(end,b)
    return {"matched":expected==observed,"expected_segments":len(expected),"received_segments":len(observed),
            "missing_frames":total-union,"overlapping_frames":overlap,"covered_frames":union,
            "leading_missing":min((a for a,b in observed),default=total),
            "trailing_missing":total-max((b for a,b in observed),default=0)}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("plan",type=Path);p.add_argument("segments",type=Path,nargs="?");p.add_argument("--plan-sha256",required=True);a=p.parse_args()
    try:
        raw=a.plan.read_bytes()
        if len(raw)>8*1024*1024 or hashlib.sha256(raw).hexdigest()!=a.plan_sha256:raise ValueError("approved plan digest")
        plan=json.loads(raw,object_pairs_hook=unique)
        if a.segments is None:
            print(json.dumps(partition(plan["total_frames"],plan["cuts"])));return 0
        actual=a.segments.read_bytes()
        if len(actual)>8*1024*1024:raise ValueError("extent")
        receipt=review(plan,json.loads(actual))
    except (OSError,ValueError,KeyError,TypeError):
        p.exit(2,"invalid frame partition evidence\n")
    print(json.dumps(receipt,sort_keys=True));return int(not receipt["matched"])

if __name__=="__main__":raise SystemExit(main())
