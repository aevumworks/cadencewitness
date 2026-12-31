"""Stage a trusted opaque animation export; publish only after approved delivery verification."""
import argparse
import hashlib
import io
import json
import os
import struct
from pathlib import Path
import tempfile

from animation_option_preflight import preflight,unique
from animation_delivery_receipt import capture,review,MAX_BYTES

FORMATS={"GIF":".gif","PNG":".png","WEBP":".webp"}
PLAN_BYTES=4*1024*1024

def pinned(path,pin,budget):
    with path.open("rb") as f:raw=f.read(budget+1)
    if len(raw)>budget or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError("approved bytes unavailable")
    return raw

def export(source,destination,plan_path,source_pin,plan_pin,mode):
    raw_plan=pinned(plan_path,plan_pin,PLAN_BYTES)
    plan=json.loads(raw_plan,object_pairs_hook=unique)
    if type(plan) is not dict or set(plan)!={"format","source_frames","options","loop"} or type(plan["loop"]) is not int or not 0<=plan["loop"]<=65535:
        raise ValueError("explicit bounded loop declaration required")
    verdict=preflight({k:v for k,v in plan.items() if k!="loop"})
    if not verdict["ready"]:
        return {"status":"preflight_rejected","published":False,"preflight":verdict},1
    fmt=plan["format"]
    if fmt not in FORMATS or destination.suffix.lower()!=FORMATS[fmt] or "duration" not in plan["options"]:
        raise ValueError("supported destination and explicit duration required")
    if mode!="exact" and fmt!="GIF":raise ValueError("GIF timing policy requires GIF output")
    if not destination.parent.is_dir():raise ValueError("existing destination parent required")
    if destination.exists() or destination.is_symlink():
        return {"status":"destination_exists","published":False},2
    source_bytes=pinned(source,source_pin,MAX_BYTES)
    approved=capture(source)
    if approved["sha256"]!=source_pin:raise ValueError("source changed")
    if len(approved["hashes"])!=plan["source_frames"]:
        return {"status":"source_roster_mismatch","published":False,"approved_frames":len(approved["hashes"]),"declared_frames":plan["source_frames"]},1
    from PIL import Image
    frames=[]
    with Image.open(io.BytesIO(source_bytes)) as im:
        for i in range(im.n_frames):
            im.seek(i)
            frames.append(im.convert("RGBA"))
    linked=False
    report=None
    temp=None
    try:
        temp=tempfile.TemporaryDirectory(prefix=".animation-guard-",dir=destination.parent)
        stage=Path(temp.name)/("output"+FORMATS[fmt])
        kwargs=dict(format=fmt,save_all=True,append_images=frames[1:],loop=plan["loop"],**plan["options"])
        if fmt=="WEBP":kwargs["lossless"]=True
        frames[0].save(stage,**kwargs)
        observed=capture(stage)
        result=review(approved,observed,source_pin,mode)
        with Image.open(stage) as check:observed_loop=check.info.get("loop")
        if result["exit"]!=0:
            return {"status":"delivery_rejected","published":False,"receipt":result},result["exit"]
        if observed_loop!=plan["loop"]:
            return {"status":"loop_declaration_rejected","published":False,"expected_loop":plan["loop"],"observed_loop":observed_loop},1
        report={"status":"published","published":True,"receipt":result,"output_loop_declaration":observed_loop}
        # Create a verified destination without replacing an existing name.
        os.link(stage,destination)
        linked=True
    finally:
        for frame in frames:frame.close()
        if temp is not None:
            try:temp.cleanup()
            except OSError:
                if not linked:raise
                # Do not report a successful link as unpublished merely
                # because cleaning up its owned staging name failed.
                report["cleanup_warning"]="owned staging directory may remain"
    return report,0

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("plan",type=Path);p.add_argument("destination",type=Path)
    p.add_argument("--require-source-sha256",required=True);p.add_argument("--require-plan-sha256",required=True)
    p.add_argument("--mode",required=True,choices=("exact","cumulative-gif","constrained-gif"))
    a=p.parse_args(argv)
    try:
        report,code=export(a.source,a.destination,a.plan,a.require_source_sha256,a.require_plan_sha256,a.mode)
    except (OSError,ValueError,TypeError,EOFError,ImportError,IndexError,OverflowError,struct.error) as exc:
        report={"status":"unavailable","published":False,"reason":type(exc).__name__};code=2
    print(json.dumps(report,sort_keys=True));return code
if __name__=="__main__":raise SystemExit(main())
