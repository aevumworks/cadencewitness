"""Read-only batch of independently approved frame count and keyframe gap checks."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path,PurePosixPath
import re
import subprocess

from keyframe_gap_receipt import exact_ms,receipt,FRAME_LIMIT

COLUMNS={"id","path","duration_ms","max_gap_ms","expected_frames","video_stream"}


def read_plan(manifest,pin=None):
    if manifest.is_symlink() or not manifest.is_file():raise ValueError("ordinary manifest required")
    with manifest.open("rb") as f:raw=f.read(65537)
    if not 0<len(raw)<=65536:raise ValueError("manifest byte budget")
    sha=hashlib.sha256(raw).hexdigest()
    if pin is not None and pin!=sha:raise ValueError("approved manifest pin mismatch")
    reader=csv.reader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True)
    header=next(reader,None)
    if not header or len(header)!=len(COLUMNS) or set(header)!=COLUMNS:
        raise ValueError("expected six unique CSV columns")
    plan=[];ids=set();paths=set()
    for row in reader:
        if len(row)!=len(header) or len(plan)>=32:raise ValueError("batch row scope")
        r=dict(zip(header,row))
        ident=r["id"];path=r["path"]
        relative=PurePosixPath(path)
        if not ident or len(ident)>128 or "\0" in ident or ident in ids:
            raise ValueError("duplicate or invalid ID")
        if (not path or len(path)>1024 or "\\" in path or ":" in path or "\0" in path or
                relative.is_absolute() or relative.as_posix()!=path or
                not relative.parts or ".." in relative.parts or
                any(part in (".","..") or part.endswith((" ",".")) for part in relative.parts)):
            raise ValueError("ordinary relative path required")
        key=os.path.normcase(path)
        if key in paths:raise ValueError("duplicate input path")
        duration=exact_ms(r["duration_ms"]);gap=exact_ms(r["max_gap_ms"])
        if duration<=0 or gap<=0 or not re.fullmatch(r"[1-9][0-9]{0,5}",r["expected_frames"]) or not re.fullmatch(r"0|[1-9][0-9]?",r["video_stream"]):
            raise ValueError("invalid declared condition")
        frames=int(r["expected_frames"]);stream=int(r["video_stream"])
        if frames>FRAME_LIMIT or stream>31:raise ValueError("review budget")
        ids.add(ident);paths.add(key)
        plan.append((ident,relative,duration,gap,frames,stream))
    if not plan:raise ValueError("at least one declared input required")
    return sha,plan


def ordinary_path(root,relative):
    p=root
    for part in relative.parts:
        p=p/part
        if p.is_symlink() or (hasattr(p,"is_junction") and p.is_junction()):
            raise ValueError("linked candidate path")
    resolved=p.resolve(strict=True)
    if not resolved.is_relative_to(root) or not resolved.is_file():raise ValueError("candidate unavailable")
    return resolved


def assess(root,plan,source_sha,review=receipt):
    if root.is_symlink() or not root.is_dir():raise ValueError("ordinary root directory required")
    root=root.resolve()
    rows=[]
    for ident,path,duration,gap,expected,stream in plan:
        try:
            r=review(ordinary_path(root,path),duration,gap,stream)
            match_count=r["frames"]==expected
            result={"id":ident,"status":"matches" if r["matches"] and match_count else "differs",
                    "expected_frames":expected,"frame_count_matches":match_count,"receipt":r}
        except (ValueError,TypeError,OSError,subprocess.SubprocessError,RecursionError):
            result={"id":ident,"status":"unverified","expected_frames":expected}
        rows.append(result)
    by_status={status:[row["id"] for row in rows if row["status"]==status]
               for status in ("matches","differs","unverified")}
    status="unverified" if by_status["unverified"] else "differs" if by_status["differs"] else "matches"
    return {"status":status,"manifest_sha256":source_sha,"input_count":len(rows),
            "input_ids_by_status":by_status,"inputs":rows}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    p.add_argument("video_root",type=Path)
    p.add_argument("--require-manifest-sha256")
    a=p.parse_args()
    try:
        pin,plan=read_plan(a.manifest,a.require_manifest_sha256)
        result=assess(a.video_root,plan,pin)
    except (OSError,ValueError,UnicodeError,csv.Error,RecursionError):
        result={"status":"unverified","reason":"invalid or unavailable batch manifest or root","input_count":0,"inputs":[]}
    print(json.dumps(result,sort_keys=True,ensure_ascii=True))
    return {"matches":0,"differs":1,"unverified":2}[result["status"]]


if __name__=="__main__":raise SystemExit(main())
