"""Check a short single-continuity HLS WebVTT segment delivery."""
import argparse
import hashlib
import json
from pathlib import Path
import re

MOD=1<<33
TS=r"[0-9]{2}:[0-5][0-9]:[0-5][0-9]\.[0-9]{3}"
ID=r"[A-Za-z0-9_-]{1,64}"


def millis(s):
    if not re.fullmatch(TS,s):raise ValueError("explicit millisecond clock required")
    h,m,rest=s.split(":");sec,ms=rest.split(".")
    return ((int(h)*60+int(m))*60+int(sec))*1000+int(ms)


def parse(text, origin, start):
    if not isinstance(text,str) or len(text)>65536 or "\r" in text:
        raise ValueError("bounded LF WebVTT required")
    blocks=text.strip("\n").split("\n\n")
    head=blocks[0].split("\n")
    if len(head)!=2 or head[0]!="WEBVTT":raise ValueError("explicit header required")
    m=re.fullmatch(r"X-TIMESTAMP-MAP=LOCAL:("+TS+r"),MPEGTS:([0-9]{1,10})",head[1])
    if not m:raise ValueError("explicit timestamp map required")
    local,pts=millis(m[1]),int(m[2])
    if pts>=MOD:raise ValueError("33-bit PTS required")
    anchor=origin+start
    delta=(pts-anchor)%MOD
    if delta==MOD//2:raise ValueError("ambiguous PTS wrap")
    mapped=anchor+(delta if delta<MOD//2 else delta-MOD)-origin
    result={}
    for block in blocks[1:]:
        lines=block.split("\n")
        if len(lines)!=3 or not re.fullmatch(ID,lines[0]) or lines[0] in result or not lines[2]:
            raise ValueError("unique authored IDs and single-line text required")
        m=re.fullmatch("("+TS+") --> ("+TS+")",lines[1])
        if not m or millis(m[1])>=millis(m[2]):raise ValueError("unsupported cue interval")
        result[lines[0]]=[mapped+90*(millis(m[1])-local),mapped+90*(millis(m[2])-local),lines[2]]
    return result


def integer(x):
    if type(x) is not int or not 0<=x<MOD:raise ValueError("bounded tick required")
    return x


def review(plan,obs):
    if set(plan)!={"origin","segments","cues","probe"} or set(obs)!={"segments","logical_ids"}:
        raise ValueError("explicit plan and observation required")
    origin=integer(plan["origin"])
    segments=plan["segments"];cues=plan["cues"]
    if not isinstance(segments,dict) or not 1<=len(segments)<=128 or not isinstance(cues,dict) or not 1<=len(cues)<=1024:
        raise ValueError("bounded roster required")
    for k,(a,b) in segments.items():
        if not re.fullmatch(ID,k) or not integer(a)<integer(b) or b>=MOD//2:raise ValueError("segment span")
    ranges=sorted(segments.values())
    if ranges[0][0]!=0 or any(a[1]!=b[0] for a,b in zip(ranges,ranges[1:])):
        raise ValueError("single contiguous sequence required")
    for k,(a,b,t) in cues.items():
        if not re.fullmatch(ID,k) or not integer(a)<integer(b)<=ranges[-1][1] or not isinstance(t,str) or not t or "\n" in t:
            raise ValueError("cue declaration")
    probe=integer(plan["probe"])
    if probe>=ranges[-1][1]:raise ValueError("probe outside sequence")
    observed=obs["segments"];logical=obs["logical_ids"]
    if not isinstance(observed,dict) or len(observed)>128 or not isinstance(logical,list) or len(logical)>1024 or any(not isinstance(x,str) for x in logical):
        raise ValueError("invalid observed roster")
    if set(observed)!=set(segments):return dict(matches=False,segment_roster_matches=False)
    parts={};fresh=None
    for k,(a,b) in segments.items():
        actual=parse(observed[k],origin,a)
        expected={i:c for i,c in cues.items() if c[0]<b and c[1]>a}
        missing=sorted(expected.keys()-actual.keys())
        extra=sorted(actual.keys()-expected.keys())
        changed=sorted(i for i in actual.keys()&expected.keys() if actual[i]!=expected[i])
        parts[k]=dict(missing=missing,extra=extra,changed=changed)
        if a<=probe<b:
            fresh=dict(expected=sorted(i for i,c in expected.items() if c[0]<=probe<c[1]),
                       observed=sorted(i for i,c in actual.items() if c[0]<=probe<c[1]))
    logical_ok=len(logical)==len(cues) and set(logical)==set(cues)
    physical=all(not any(p.values()) for p in parts.values())
    return dict(matches=physical and logical_ok,segment_roster_matches=True,physical_matches=physical,
                logical_roster_matches=logical_ok,segments=parts,probe=fresh)


def load(path,pin=None):
    with Path(path).open("rb") as f:raw=f.read(4*1024*1024+1)
    if len(raw)>4*1024*1024 or (pin is not None and hashlib.sha256(raw).hexdigest()!=pin):raise ValueError("evidence pin")
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result:raise ValueError("duplicate member")
            result[k]=v
        return result
    return json.loads(raw.decode("utf8"),object_pairs_hook=unique)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("plan");p.add_argument("observed")
    p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:r=review(load(a.plan,a.require_plan_sha256),load(a.observed))
    except (OSError,ValueError,TypeError,KeyError,RecursionError):p.exit(2,"subtitle evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])


if __name__=="__main__":raise SystemExit(main())
