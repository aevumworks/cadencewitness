"""Verify each delivered scene's ordered decoded-frame hashes against one approved source ledger."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from scene_partition_receipt import partition, unique

MAX_BYTES = 32 * 1024 * 1024
MAX_FRAMES = 100000

def hashes(values):
    if type(values) is not list or len(values) > MAX_FRAMES or any(
        type(x) is not str or re.fullmatch(r"[0-9a-f]{64}", x) is None for x in values
    ):
        raise ValueError("bounded SHA-256 frame roster required")
    return values

def review(plan, observed):
    if type(plan) is not dict or set(plan) != {"source", "cuts"}:
        raise ValueError("source ledger and cuts required")
    source = hashes(plan["source"])
    ranges = partition(len(source), plan["cuts"])
    if type(observed) is not list or len(observed) > len(ranges):
        raise ValueError("ordered scene slots required")
    rows = []
    for index, (start, stop) in enumerate(ranges):
        value = observed[index] if index < len(observed) else None
        if value is None:
            rows.append({"slot": index, "expected_frames": stop-start, "status": "unverified"})
            continue
        value = hashes(value)
        expected = source[start:stop]
        first = next((i for i,(a,b) in enumerate(zip(expected,value)) if a != b), None)
        if first is None and len(expected) != len(value):
            first = min(len(expected),len(value))
        rows.append({"slot":index,"expected_frames":stop-start,"received_frames":len(value),
                     "first_difference":first,"status":"match" if first is None else "differs"})
    return {"slots":rows,"matched":all(r["status"]=="match" for r in rows),
            "unverified":sum(r["status"]=="unverified" for r in rows)}

def read(path):
    with path.open("rb") as f:
        raw = f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES: raise ValueError("ledger too large")
    return raw

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path);p.add_argument("observed",type=Path)
    p.add_argument("--plan-sha256",required=True);a=p.parse_args()
    try:
        raw=read(a.plan)
        if hashlib.sha256(raw).hexdigest()!=a.plan_sha256:raise ValueError("plan digest")
        result=review(json.loads(raw,object_pairs_hook=unique),json.loads(read(a.observed),object_pairs_hook=unique))
    except (OSError,ValueError,TypeError,KeyError):
        p.exit(2,"invalid scene identity evidence\n")
    print(json.dumps(result,sort_keys=True))
    return 2 if result["unverified"] else int(not result["matched"])

if __name__=="__main__":raise SystemExit(main())
