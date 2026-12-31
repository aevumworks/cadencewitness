"""Validate supported Pillow animation per-source-frame option cardinality before export."""
import argparse
import hashlib
import json
from pathlib import Path

FIELDS={"GIF":{"duration","disposal"},"PNG":{"duration","disposal","blend"},"WEBP":{"duration"},"AVIF":{"duration"}}
MAX_FRAMES=100000
MAX_BYTES=4*1024*1024

def unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError("duplicate JSON key")
        result[k]=v
    return result

def preflight(plan):
    if type(plan) is not dict or set(plan)!={"format","source_frames","options"}:raise ValueError("explicit format, source_frames, options required")
    fmt,n,options=plan["format"],plan["source_frames"],plan["options"]
    if type(fmt) is not str or fmt not in FIELDS or type(n) is not int or not 1<=n<=MAX_FRAMES or type(options) is not dict:
        raise ValueError("supported bounded frame plan required")
    if not set(options)<=FIELDS[fmt]:raise ValueError("unsupported option in this preflight")
    issues=[]
    for field,value in sorted(options.items()):
        values=value if type(value) is list else [value]
        if len(values)>MAX_FRAMES:raise ValueError("option count budget")
        if type(value) is list and len(value)!=n:
            issues.append({"field":field,"expected":n,"actual":len(values),"reason":"per-frame cardinality"})
        max_value=2**31-1 if field=="duration" else (3 if fmt=="GIF" else 2 if field=="disposal" else 1)
        if any(type(x) is not int or not 0<=x<=max_value for x in values):
            issues.append({"field":field,"reason":"unsupported integer value"})
    return {"format":fmt,"source_frames":n,"issues":issues,"ready":not issues}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("plan",type=Path);p.add_argument("--require-plan-sha256",required=True);a=p.parse_args(argv)
    try:
        with a.plan.open("rb") as f:raw=f.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES or hashlib.sha256(raw).hexdigest()!=a.require_plan_sha256:raise ValueError("plan pin or size")
        result=preflight(json.loads(raw,object_pairs_hook=unique))
    except (OSError,ValueError,TypeError) as e:
        print(json.dumps({"status":"unavailable","reason":type(e).__name__}));return 2
    print(json.dumps(result,sort_keys=True));return 0 if result["ready"] else 1
if __name__=="__main__":raise SystemExit(main())
