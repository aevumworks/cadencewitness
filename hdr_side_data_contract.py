"""Export and verify a compact pinned HDR declaration-only contract."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import subprocess
from hdr_side_data_receipt import FIELDS,NAMES,FRAME_LIMIT,declarations,probe,compare,file_hash

HEX=re.compile(r"[a-f0-9]{64}\Z")
LIMIT=4*1024*1024
SCHEMA="cadencewitness.hdr.v1"


def fields_ok(fields):
    if type(fields) is not list or not fields or len(set(fields))!=len(fields) or set(fields)-set(FIELDS):
        raise ValueError("distinct selected HDR fields required")


def exact_pts(value):
    if type(value) is not str or not re.fullmatch(r"-?[0-9]{1,24}(?:/[1-9][0-9]{0,23})?",value):
        raise ValueError("invalid rational timestamp")
    q=Fraction(value)
    if str(q)!=value:raise ValueError("noncanonical timestamp")
    return q


def construct(observation,pin,fields,stream):
    fields_ok(fields)
    pts,metadata=observation
    groups=[]
    for row in metadata:
        selected={k:row[k] for k in fields}
        if any(v is None for v in selected.values()):raise ValueError("unavailable approved declaration")
        if groups and groups[-1]["values"]==selected:groups[-1]["count"]+=1
        else:groups.append({"count":1,"values":selected})
    return {"schema":SCHEMA,"approved_sha256":pin,"video_stream":stream,"fields":fields,
            "pts_seconds":[str(p) for p in pts],"runs":groups}


def decode(data):
    if type(data) is not dict or set(data)!={"schema","approved_sha256","video_stream","fields","pts_seconds","runs"} or data["schema"]!=SCHEMA:
        raise ValueError("invalid HDR contract")
    if type(data["approved_sha256"]) is not str or not HEX.fullmatch(data["approved_sha256"]):raise ValueError("approved media digest required")
    stream=data["video_stream"];fields=data["fields"];fields_ok(fields)
    if type(stream) is not int or not 0<=stream<=31:raise ValueError("video stream")
    stamps=data["pts_seconds"];runs=data["runs"]
    if type(stamps) is not list or not 1<=len(stamps)<=FRAME_LIMIT or type(runs) is not list or not 1<=len(runs)<=len(stamps):
        raise ValueError("bounded exact frame inventory")
    pts=[exact_pts(x) for x in stamps]
    if any(b<=a for a,b in zip(pts,pts[1:])):raise ValueError("nonmonotone timestamp")
    reverse={v:k for k,v in NAMES.items()}
    expanded=[];last=None
    for row in runs:
        if type(row) is not dict or set(row)!={"count","values"} or type(row["count"]) is not int or not 1<=row["count"]<=len(pts)-len(expanded):
            raise ValueError("invalid declaration run extent")
        values=row["values"]
        if type(values) is not dict or set(values)!=set(fields) or any(type(v) is not dict for v in values.values()) or values==last:
            raise ValueError("invalid declaration run")
        normalized=declarations([{"side_data_type":reverse[k],**v} for k,v in values.items()])
        if {k:normalized[k] for k in fields}!=values:raise ValueError("unsupported or noncanonical declaration")
        expanded.extend([normalized]*row["count"]);last=values
    if len(expanded)!=len(pts):raise ValueError("run coverage mismatch")
    return (pts,expanded),fields,stream


def load(path,pin):
    if path.is_symlink() or not path.is_file():raise ValueError("ordinary contract required")
    with path.open("rb") as f:raw=f.read(LIMIT+1)
    if not 0<len(raw)<=LIMIT or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError("approved HDR contract pin mismatch")
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError("duplicate contract key")
            out[k]=v
        return out
    data=json.loads(raw.decode("utf8"),object_pairs_hook=unique)
    return data,decode(data)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="cmd",required=True)
    capture=sub.add_parser("capture");capture.add_argument("approved",type=Path)
    capture.add_argument("--field",action="append",choices=FIELDS,required=True)
    capture.add_argument("--video-stream",type=int,default=0)
    capture.add_argument("--require-approved-sha256",required=True)
    capture.add_argument("--out",type=Path,required=True)
    verify=sub.add_parser("verify");verify.add_argument("contract",type=Path);verify.add_argument("received",type=Path)
    verify.add_argument("--require-contract-sha256",required=True)
    a=parser.parse_args()
    try:
        if a.cmd=="capture":
            if file_hash(a.approved)!=a.require_approved_sha256:raise ValueError("approved media pin mismatch")
            observation,pin=probe(a.approved,a.video_stream)
            if pin!=a.require_approved_sha256:raise ValueError("updated approved media")
            data=construct(observation,pin,a.field,a.video_stream);decode(data)
            raw=(json.dumps(data,sort_keys=True,indent=2)+"\n").encode("ascii")
            if len(raw)>LIMIT:raise ValueError("contract byte budget")
            with a.out.open("xb") as f:f.write(raw)
            result={"contract_sha256":hashlib.sha256(raw).hexdigest(),"approved_sha256":pin,
                    "frames":len(data["pts_seconds"]),"runs":len(data["runs"])}
            code=0
        else:
            data,(before,fields,stream)=load(a.contract,a.require_contract_sha256)
            after,received=probe(a.received,stream)
            result={**compare(before,after,fields),"approved_sha256":data["approved_sha256"],
                    "received_sha256":received,"contract_sha256":a.require_contract_sha256}
            code=2 if result["unavailable"] else int(not result["matches"])
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError,RecursionError):
        parser.exit(2,"HDR declaration contract evidence unavailable\n")
    print(json.dumps(result,sort_keys=True));return code


if __name__=="__main__":raise SystemExit(main())
