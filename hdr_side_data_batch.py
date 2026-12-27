"""Batch selected HDR frame declarations against independently pinned references."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess

from hdr_side_data_receipt import FIELDS,compare,probe,file_hash
from keyframe_gap_batch import ordinary_path
from hdr_side_data_contract import load as load_contract

COLUMNS={"id","approved_path","received_path","approved_sha256","fields","video_stream"}
HEX=re.compile(r"[a-f0-9]{64}\Z")


def relative_path(value):
    p=PurePosixPath(value)
    if (not value or len(value)>1024 or any(c in value for c in "\\:\0") or p.is_absolute()
            or p.as_posix()!=value or not p.parts or ".." in p.parts
            or any(part in (".","..") or part.endswith((" ",".")) for part in p.parts)):
        raise ValueError("ordinary relative path required")
    return p


def read_plan(manifest,pin=None):
    if manifest.is_symlink() or not manifest.is_file():raise ValueError("ordinary manifest required")
    with manifest.open("rb") as f:raw=f.read(65537)
    if not 0<len(raw)<=65536:raise ValueError("manifest byte budget")
    digest=hashlib.sha256(raw).hexdigest()
    if pin is not None and pin!=digest:raise ValueError("approved manifest pin mismatch")
    reader=csv.reader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True)
    header=next(reader,None)
    if not header or len(header)!=len(COLUMNS) or set(header)!=COLUMNS:raise ValueError("expected exact CSV columns")
    rows=[];ids=set();deliveries=set();approved_pins={}
    for row in reader:
        if len(row)!=len(header) or len(rows)>=32:raise ValueError("batch row scope")
        r=dict(zip(header,row));ident=r["id"]
        if not ident.strip() or len(ident)>128 or any(ord(c)<32 for c in ident) or ident in ids:
            raise ValueError("duplicate or invalid ID")
        a,b=relative_path(r["approved_path"]),relative_path(r["received_path"])
        stream=r["video_stream"];selected=r["fields"].split("|")
        pin=r["approved_sha256"]
        if not HEX.fullmatch(pin) or not re.fullmatch(r"0|[1-9][0-9]?",stream) or int(stream)>31:
            raise ValueError("invalid approved hash or stream")
        if not selected or len(set(selected))!=len(selected) or set(selected)-set(FIELDS):
            raise ValueError("distinct supported selected HDR fields")
        key=(os.path.normcase(str(b)),int(stream));ak=os.path.normcase(str(a))
        if key in deliveries or (ak in approved_pins and approved_pins[ak]!=pin):
            raise ValueError("duplicate delivery stream or conflicting reference pin")
        deliveries.add(key);approved_pins[ak]=pin;ids.add(ident)
        rows.append((ident,a,b,pin,tuple(selected),int(stream)))
    if not rows:raise ValueError("nonempty batch required")
    return digest,rows


def root_path(root):
    root=root.absolute()
    for p in (root,*root.parents):
        if p.is_symlink() or (hasattr(p,"is_junction") and p.is_junction()):raise ValueError("linked root")
    if not root.is_dir():raise ValueError("ordinary root required")
    return root.resolve()


def assess(approved_root,received_root,plan,manifest_sha,read=probe):
    ar,rr=root_path(approved_root),root_path(received_root)
    if ar.is_relative_to(rr) or rr.is_relative_to(ar):raise ValueError("separate approved and delivered roots required")
    results=[]
    for ident,a,b,pin,fields,stream in plan:
        try:
            approved=ordinary_path(ar,a);received=ordinary_path(rr,b)
            if approved.samefile(received):raise ValueError("same file is not independent delivery")
            if file_hash(approved)!=pin:raise ValueError("approved hash mismatch")
            aa,actual=read(approved,stream)
            if actual!=pin:raise ValueError("changed reference")
            bb,received_sha=read(received,stream)
            result=compare(aa,bb,fields)
            status="unverified" if result["unavailable"] else "matches" if result["matches"] else "differs"
            results.append({"id":ident,"status":status,"approved_sha256":pin,"received_sha256":received_sha,"receipt":result})
        except (OSError,ValueError,TypeError,subprocess.SubprocessError,RecursionError):
            results.append({"id":ident,"status":"unverified","approved_sha256":pin})
    return aggregate(results,manifest_sha)


def aggregate(results,manifest_sha):
    groups={s:[r["id"] for r in results if r["status"]==s] for s in ("matches","differs","unverified")}
    status="unverified" if groups["unverified"] else "differs" if groups["differs"] else "matches"
    return {"scope":"hdr_side_data_batch","status":status,"manifest_sha256":manifest_sha,
            "input_count":len(results),"input_ids_by_status":groups,"inputs":results}


def read_contract_plan(manifest,pin=None):
    if manifest.is_symlink() or not manifest.is_file():raise ValueError("ordinary manifest required")
    with manifest.open("rb") as f:raw=f.read(65537)
    if not 0<len(raw)<=65536:raise ValueError("manifest byte budget")
    digest=hashlib.sha256(raw).hexdigest()
    if pin is not None and pin!=digest:raise ValueError("approved manifest pin mismatch")
    reader=csv.reader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True)
    header=next(reader,None);columns={"id","contract_path","received_path","contract_sha256"}
    if not header or len(header)!=len(columns) or set(header)!=columns:raise ValueError("expected contract CSV columns")
    result=[];ids=set();deliveries=set();pins={}
    for row in reader:
        if len(row)!=len(header) or len(result)>=32:raise ValueError("batch row scope")
        r=dict(zip(header,row));ident=r["id"];pin=r["contract_sha256"]
        if not ident.strip() or len(ident)>128 or any(ord(c)<32 for c in ident) or ident in ids or not HEX.fullmatch(pin):
            raise ValueError("invalid ID or independently approved contract pin")
        a,b=relative_path(r["contract_path"]),relative_path(r["received_path"])
        ak,bk=os.path.normcase(str(a)),os.path.normcase(str(b))
        if bk in deliveries or (ak in pins and pins[ak]!=pin):raise ValueError("repeated delivery or conflicting contract pin")
        ids.add(ident);deliveries.add(bk);pins[ak]=pin
        result.append((ident,a,b,pin))
    if not result:raise ValueError("nonempty contract roster required")
    return digest,result


def assess_contracts(contract_root,received_root,plan,manifest_sha,read=probe):
    ar,rr=root_path(contract_root),root_path(received_root)
    if ar.is_relative_to(rr) or rr.is_relative_to(ar):raise ValueError("separate contract and delivery roots required")
    results=[]
    for ident,a,b,pin in plan:
        try:
            data,(before,fields,stream)=load_contract(ordinary_path(ar,a),pin)
            after,received_sha=read(ordinary_path(rr,b),stream)
            report=compare(before,after,fields)
            status="unverified" if report["unavailable"] else "matches" if report["matches"] else "differs"
            results.append({"id":ident,"status":status,"contract_sha256":pin,
                            "approved_sha256":data["approved_sha256"],"received_sha256":received_sha,"receipt":report})
        except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError,RecursionError):
            results.append({"id":ident,"status":"unverified","contract_sha256":pin})
    return aggregate(results,manifest_sha)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path);p.add_argument("approved_root",type=Path);p.add_argument("received_root",type=Path)
    p.add_argument("--require-manifest-sha256")
    p.add_argument("--contracts",action="store_true",help="approved_root contains independently pinned compact contract JSON, not videos")
    a=p.parse_args()
    try:
        if a.contracts:
            pin,plan=read_contract_plan(a.manifest,a.require_manifest_sha256)
            result=assess_contracts(a.approved_root,a.received_root,plan,pin)
        else:
            pin,plan=read_plan(a.manifest,a.require_manifest_sha256)
            result=assess(a.approved_root,a.received_root,plan,pin)
    except (OSError,ValueError,TypeError,csv.Error,RecursionError):
        result={"status":"unverified","input_count":0,"inputs":[]}
    print(json.dumps(result,sort_keys=True,ensure_ascii=True))
    return {"matches":0,"differs":1,"unverified":2}[result["status"]]


if __name__=="__main__":raise SystemExit(main())
