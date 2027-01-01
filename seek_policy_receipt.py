"""Independently distinguish presentation intervals from first-sample seek selection."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path


def ratio(pair):
    if not isinstance(pair,list) or len(pair)!=2 or any(type(x) is not int for x in pair) or pair[1]<=0:
        raise ValueError("explicit rational required")
    return Fraction(*pair)


def prepare(labels,fps,policy):
    rate=ratio(fps)
    if rate<=0 or policy not in ("presentation","first-at-or-after"):
        raise ValueError("positive rate, nonnegative time and explicit policy")
    if not isinstance(labels,list) or not 1<=len(labels)<=100_000 or any(type(x) is not int for x in labels):
        raise ValueError("bounded integer frame labels")
    return rate


def select_prepared(labels,rate,time,policy):
    t=ratio(time)
    if t<0:raise ValueError("nonnegative request time")
    x=t*rate
    if x>=len(labels):return {"status":"no_frame"}
    index=x.numerator//x.denominator
    if policy=="first-at-or-after" and x.denominator!=1:index+=1
    if index>=len(labels):return {"status":"no_frame"}
    pts=Fraction(index,1)/rate
    return {"status":"frame","label":labels[index],"timestamp":[pts.numerator,pts.denominator]}


def select(labels,fps,time,policy):
    return select_prepared(labels,prepare(labels,fps,policy),time,policy)


def review(plan,observed):
    requests=plan["requests"]
    if not isinstance(requests,dict) or not requests or len(requests)>4096 or not isinstance(observed,dict):
        raise ValueError("bounded request roster")
    rate=prepare(plan["labels"],plan["fps"],plan["policy"])
    wrong=[];unavailable=[];passed=0
    for key,time in requests.items():
        want=select_prepared(plan["labels"],rate,time,plan["policy"])
        # Observation has explicit status (absence is not a decode failure).
        got=observed.get(key)
        if got is None or got=={"status":"unavailable"}:
            unavailable.append(key);continue
        if want["status"]=="frame":
            ok=(isinstance(got,dict) and set(got)=={"status","label"} and got["status"]=="frame"
                and type(got["label"]) is int and got["label"]==want["label"])
        else:ok=got=={"status":"no_frame"}
        if ok:passed+=1
        else:wrong.append(key)
    extra=sorted(observed.keys()-requests.keys())
    return {"matched":not wrong and not unavailable and not extra,"accepted":passed,
            "wrong":wrong,"unavailable":unavailable,"unexpected":extra}


def unique(pairs):
    out={}
    for key,val in pairs:
        if key in out:raise ValueError("duplicate request")
        out[key]=val
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path)
    p.add_argument("observed",type=Path)
    p.add_argument("--plan-sha256",required=True)
    a=p.parse_args()
    try:
        raw=a.plan.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=a.plan_sha256:
            raise ValueError("approved plan digest")
        result=review(json.loads(raw,object_pairs_hook=unique),json.loads(a.observed.read_bytes(),object_pairs_hook=unique))
    except (ValueError,OSError,TypeError,KeyError):
        p.exit(2,"invalid seek policy evidence\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matched"])


if __name__=="__main__":
    raise SystemExit(main())
