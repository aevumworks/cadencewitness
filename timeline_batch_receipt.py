"""Review declared video slots against pinned independent reference files."""
import argparse
import hashlib
import json
from pathlib import Path,PurePosixPath
import re
import subprocess
import sys

from keyframe_gap_batch import ordinary_path


def sha256(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()


def read_plan(path,pin):
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError("duplicate member")
            out[k]=v
        return out
    with path.open("rb") as f:raw=f.read(65537)
    if len(raw)>65536 or hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError("manifest budget or pin mismatch")
    rows=json.loads(raw.decode("utf-8"),object_pairs_hook=unique)
    if type(rows) is not list or not 1<=len(rows)<=64:raise ValueError("manifest scope")
    seen=set(); names=set()
    for row in rows:
        if type(row) is not dict or set(row)!={"id","reference","candidate","reference_sha256"}:
            raise ValueError("manifest fields")
        if any(not isinstance(x,str) or not x or "\0" in x for x in row.values()):
            raise ValueError("manifest value")
        if len(row["id"])>128 or row["id"] in seen or not re.fullmatch("[0-9a-f]{64}",row["reference_sha256"]):
            raise ValueError("ambiguous ID or pin")
        seen.add(row["id"])
        for field in ("reference","candidate"):
            name=row[field];p=PurePosixPath(name)
            if len(name)>1024 or "\\" in name or ":" in name or p.is_absolute() or p.as_posix()!=name or not p.parts or ".." in p.parts or any(x.endswith((" ",".")) for x in p.parts):
                raise ValueError("ordinary relative path required")
        if row["candidate"].casefold() in names:raise ValueError("duplicate candidate path")
        names.add(row["candidate"].casefold())
    return rows


def run_review(reference,candidate):
    args=[sys.executable,"-S","-B",str(Path(__file__).resolve().with_name("timeline_receipt.py")),
          str(reference),str(candidate),"--require-stream-duration","--require-reported-geometry"]
    p=subprocess.run(args,capture_output=True,text=True,timeout=60)
    if p.returncode not in (0,1):raise ValueError("native evidence unavailable")
    r=json.loads(p.stdout)
    if type(r.get("matched")) is not bool or r["matched"]!=(p.returncode==0):
        raise ValueError("invalid native result")
    return r


def assess(rows,reference_root,candidate_root,check=run_review):
    for root in (reference_root,candidate_root):
        if root.is_symlink() or not root.is_dir():raise ValueError("ordinary root required")
    reference_root=reference_root.resolve();candidate_root=candidate_root.resolve()
    if reference_root.is_relative_to(candidate_root) or candidate_root.is_relative_to(reference_root):
        raise ValueError("roots must be disjoint")
    result=[]
    for row in rows:
        try:
            r=ordinary_path(reference_root,PurePosixPath(row["reference"]))
            c=ordinary_path(candidate_root,PurePosixPath(row["candidate"]))
            if sha256(r)!=row["reference_sha256"]:raise ValueError("reference pin mismatch")
            before=c.stat()
            evidence=check(r,c)
            after=c.stat()
            if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns) or sha256(r)!=row["reference_sha256"]:
                raise ValueError("file changed during review")
            result.append({"id":row["id"],"status":"matches" if evidence["matched"] else "differs","receipt":evidence})
        except (OSError,ValueError,TypeError,subprocess.SubprocessError,RecursionError):
            result.append({"id":row["id"],"status":"unverified"})
    statuses={s:[x["id"] for x in result if x["status"]==s] for s in ("matches","differs","unverified")}
    overall="unverified" if statuses["unverified"] else "differs" if statuses["differs"] else "matches"
    return {"status":overall,"input_ids_by_status":statuses,"inputs":result}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path);p.add_argument("reference_root",type=Path);p.add_argument("candidate_root",type=Path)
    p.add_argument("--require-manifest-sha256",required=True)
    a=p.parse_args()
    try:
        rows=read_plan(a.manifest,a.require_manifest_sha256)
        result=assess(rows,a.reference_root,a.candidate_root)
    except (OSError,ValueError,TypeError,RecursionError):
        result={"status":"unverified","reason":"invalid manifest, pin or roots"}
    print(json.dumps(result,sort_keys=True))
    return {"matches":0,"differs":1,"unverified":2}[result["status"]]
if __name__=="__main__":raise SystemExit(main())
