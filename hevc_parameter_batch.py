"""Review a pinned roster of independently approved HEVC delivery contracts."""
import argparse
import csv
import json
from pathlib import Path
import subprocess

from hdr_side_data_batch import read_contract_plan, root_path
from keyframe_gap_batch import ordinary_path
from hevc_parameter_contract import verify, sha_file


def assess(contract_root,received_root,plan,manifest_sha,review=verify,file_hash=sha_file):
    ar,rr=root_path(contract_root),root_path(received_root)
    if ar.is_relative_to(rr) or rr.is_relative_to(ar):
        raise ValueError("separate contract and received roots required")
    results=[]
    for ident,a,b,pin in plan:
        try:
            approved=ordinary_path(ar,a);received=ordinary_path(rr,b)
            before=file_hash(received)
            receipt=review(approved,pin,received)
            if file_hash(received)!=before:raise ValueError("received file changed")
            results.append({"id":ident,"status":"matches" if receipt["matches"] else "differs",
                            "contract_sha256":pin,"received_sha256":before,"receipt":receipt})
        except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError,RecursionError):
            results.append({"id":ident,"status":"unverified","contract_sha256":pin})
    groups={s:[r["id"] for r in results if r["status"]==s] for s in ("matches","differs","unverified")}
    status="unverified" if groups["unverified"] else "differs" if groups["differs"] else "matches"
    return {"scope":"hevc_parameter_contract_batch","status":status,"manifest_sha256":manifest_sha,
            "input_count":len(results),"input_ids_by_status":groups,"inputs":results}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path);p.add_argument("contract_root",type=Path);p.add_argument("received_root",type=Path)
    p.add_argument("--require-manifest-sha256",required=True);a=p.parse_args()
    try:
        pin,plan=read_contract_plan(a.manifest,a.require_manifest_sha256)
        result=assess(a.contract_root,a.received_root,plan,pin)
    except (OSError,ValueError,TypeError,csv.Error,RecursionError):
        p.exit(2,"HEVC batch manifest unavailable\n")
    print(json.dumps(result,sort_keys=True))
    return {"matches":0,"differs":1,"unverified":2}[result["status"]]


if __name__=="__main__":raise SystemExit(main())
