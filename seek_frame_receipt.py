"""Review exact frame labels for fixed seek requests, separate from playback."""
import argparse
import hashlib
import json
from pathlib import Path


def review(plan,observations):
    if not isinstance(plan,dict) or not plan or len(plan)>4096 or not isinstance(observations,dict):
        raise ValueError("bounded request and observation rosters")
    expected={}
    for key,row in plan.items():
        if (type(key) is not str or not key or not isinstance(row,dict)
            or set(row)!={"request_tenths","expected_frame"}
            or type(row["request_tenths"]) is not int or row["request_tenths"]<0
            or type(row["expected_frame"]) is not int or row["expected_frame"]<0):
            raise ValueError("explicit nonnegative request time and frame label")
        expected[key]=row["expected_frame"]
    unavailable=[];wrong=[];accepted=[]
    for key,frame in expected.items():
        observed=observations.get(key)
        if observed is None:unavailable.append(key)
        elif type(observed) is not int or observed!=frame:wrong.append(key)
        else:accepted.append(key)
    extra=sorted(observations.keys()-expected.keys())
    return {"matched":not wrong and not unavailable and not extra,"accepted":len(accepted),
            "wrong":wrong,"unavailable":unavailable,"unexpected":extra}


def unique(pairs):
    out={}
    for key,value in pairs:
        if key in out:raise ValueError("duplicate request key")
        out[key]=value
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path)
    p.add_argument("observed",type=Path)
    p.add_argument("--plan-sha256",required=True)
    a=p.parse_args()
    try:
        raw=a.plan.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=a.plan_sha256:raise ValueError("approved plan pin")
        result=review(json.loads(raw,object_pairs_hook=unique),json.loads(a.observed.read_bytes(),object_pairs_hook=unique))
    except (ValueError,OSError,TypeError):
        p.exit(2,"invalid seek evidence\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matched"])


if __name__=="__main__":
    raise SystemExit(main())
