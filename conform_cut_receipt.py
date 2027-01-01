"""Compare a straight-cut, single-track integer target-frame ledger to an approved rational plan."""
import argparse,hashlib,json
from fractions import Fraction
from pathlib import Path
LIMIT=2*1024*1024

def decode(raw):
    if type(raw) is not bytes or len(raw)>LIMIT:raise ValueError("bounded JSON required")
    def unique(items):
        d={}
        for k,v in items:
            if k in d:raise ValueError("duplicate JSON key")
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=unique)

def rate(v):
    if type(v) is not list or len(v)!=2 or any(type(x) is not int or not 1<=x<=1000000 for x in v):
        raise ValueError("positive exact rational rate required")
    return Fraction(*v)

def nearest(x):
    if x<0:raise ValueError("nonnegative relative boundary")
    return (2*x.numerator+x.denominator)//(2*x.denominator)

def plan_rows(plan):
    if type(plan) is not dict or set(plan)!={"target_rate","segments"} or type(plan["segments"]) is not list or not 1<=len(plan["segments"])<=10000:
        raise ValueError("explicit single-track plan required")
    target=rate(plan["target_rate"]);rows=[];ids=set();prefix=Fraction(0)
    for seg in plan["segments"]:
        if type(seg) is not dict or set(seg)!={"id","frames","rate"}:
            raise ValueError("exact segment fields required")
        ident=seg["id"];n=seg["frames"]
        if type(ident) is not str or not ident or len(ident)>256 or ident in ids or type(n) is not int or not 1<=n<=100000000:
            raise ValueError("unambiguous positive source segment required")
        ids.add(ident);begin=prefix;prefix+=Fraction(n,1)*target/rate(seg["rate"])
        # Bound rational arithmetic growth for mixed unusual rates.
        if prefix.denominator.bit_length()>4096 or prefix.numerator.bit_length()>4096:raise ValueError("mixed-rate rational bound")
        start,end=nearest(begin),nearest(prefix)
        if end>10**15:raise ValueError("target frame extent exceeds bound")
        rows.append({"id":ident,"start":start,"end":end})
    return rows,prefix

def review(plan,candidate,pin):
    if hashlib.sha256(plan).hexdigest()!=pin:raise ValueError("approved source plan pin mismatch")
    expected,exact_total=plan_rows(decode(plan));actual=decode(candidate)
    if type(actual) is not list or len(actual)>10000:raise ValueError("bounded target roster")
    seen=set()
    for row in actual:
        if type(row) is not dict or set(row)!={"id","start","end"} or type(row["id"]) is not str or not row["id"] or len(row["id"])>256 or row["id"] in seen:
            raise ValueError("target row unavailable")
        seen.add(row["id"])
        if any(type(row[k]) is not int or not 0<=row[k]<=10**15 for k in ("start","end")) or row["end"]<row["start"]:
            raise ValueError("integer nonnegative half-open target range required")
    e={r["id"]:(r["start"],r["end"]) for r in expected};a={r["id"]:(r["start"],r["end"]) for r in actual}
    zero=[r["id"] for r in expected if r["start"]==r["end"]]
    return {"matches":expected==actual and not zero,"zero_frame_segments":zero,
            "missing":sorted(e.keys()-a.keys()),"extra":sorted(a.keys()-e.keys()),
            "changed_boundaries":sorted(k for k in e.keys()&a.keys() if e[k]!=a[k]),
            "same_order":[r["id"] for r in expected]==[r["id"] for r in actual],
            "expected_end":expected[-1]["end"],"actual_end":actual[-1]["end"] if actual else None,
            "exact_total_target_frames":str(exact_total)}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("approved",type=Path);p.add_argument("actual",type=Path);p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:
        def read(path):
            with path.open("rb") as f:return f.read(LIMIT+1)
        r=review(read(a.approved),read(a.actual),a.require_approved_sha256)
    except (OSError,ValueError,TypeError,RecursionError,OverflowError):
        print(json.dumps({"status":"unavailable"}));return 2
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])
if __name__=="__main__":raise SystemExit(main())
