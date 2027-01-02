"""Read-only receipt and explicit single-track line-stack projection for plain SRT."""
import argparse
import hashlib
import json
import os
import tempfile
import re
from pathlib import Path

MAX_BYTES=1024*1024
MAX_CUES=1000
TIMECODE=re.compile(r"(\d{2}):(\d{2}):(\d{2}),(\d{3})\Z")


def ms(value):
    m=TIMECODE.fullmatch(value)
    if not m:
        raise ValueError("timestamp")
    h,m,s,f=map(int,m.groups())
    if m>=60 or s>=60:
        raise ValueError("timestamp")
    return ((h*60+m)*60+s)*1000+f


def stamp(t):
    h,r=divmod(t,3600000);m,r=divmod(r,60000);s,f=divmod(r,1000)
    return f"{h:02d}:{m:02d}:{s:02d},{f:03d}"


def plain(s):
    return bool(s and s==s.strip() and len(s)<=256 and not any(
        x in s for x in "<>{}\r\n\t") and all(ord(c)>=32 and ord(c)!=127 for c in s))


def parse(raw,source=False):
    if len(raw)>MAX_BYTES:
        raise ValueError("SRT file budget")
    text=raw.decode("utf-8").replace("\r\n","\n").strip("\n")
    if not text:
        raise ValueError("empty SRT")
    blocks=re.split(r"\n\n+",text)
    if len(blocks)>MAX_CUES:
        raise ValueError("cue budget")
    rows=[]
    for i,b in enumerate(blocks,1):
        parts=b.split("\n")
        if len(parts)<3 or parts[0]!=str(i):
            raise ValueError("cue roster")
        fields=parts[1].split(" --> ")
        if len(fields)!=2:
            raise ValueError("cue times")
        a,z=map(ms,fields);lines=tuple(parts[2:])
        if not 0<=a<z or not all(plain(s) for s in lines) or (source and len(lines)!=1):
            raise ValueError("unsupported cue profile")
        if rows and (a<rows[-1][0] or (not source and a<rows[-1][1])):
            raise ValueError("unordered or overlapping delivery")
        rows.append((a,z,lines))
    if source and len({r[2] for r in rows})!=len(rows):
        raise ValueError("source lines must be distinct")
    return rows


def project(rows):
    """Explicit ordered line stack at each half-open interval; no style or layout."""
    boundaries=sorted({v for a,b,_ in rows for v in (a,b)})
    out=[]
    for a,b in zip(boundaries,boundaries[1:]):
        active=tuple(s for start,end,lines in rows if start<=a<end for s in lines)
        if not active:
            continue
        if out and out[-1][1]==a and out[-1][2]==active:
            out[-1]=(out[-1][0],b,active)
        else:
            out.append((a,b,active))
    if len(out)>MAX_CUES:
        raise ValueError("projected cue budget")
    return out


def render(rows):
    out="\n\n".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n"+"\n".join(lines)
                    for i,(a,b,lines) in enumerate(rows,1))+"\n"
    raw=out.encode("utf-8")
    if len(raw)>MAX_BYTES:
        raise ValueError("projection file budget")
    return raw


def review(source,delivery):
    # Compare actual delivered timeline on all source/delivery boundaries.
    # Separate from serialization and coalescing performed by project().
    boundaries=sorted({v for a,b,_ in source+delivery for v in (a,b)})
    wrong=0;wrong_ms=0;missing_line_ms=0
    for a,b in zip(boundaries,boundaries[1:]):
        expected=tuple(s for start,end,lines in source if start<=a<end for s in lines)
        observed=tuple(s for start,end,lines in delivery if start<=a<end for s in lines)
        if expected!=observed:
            wrong+=1;wrong_ms+=b-a
            missing_line_ms+=sum(s not in observed for s in expected)*(b-a)
    return dict(accepted=not wrong,wrong_intervals=wrong,wrong_ms=wrong_ms,
                missing_line_ms=missing_line_ms)


def read(path):
    with Path(path).open("rb") as f:
        raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:
        raise ValueError("file budget")
    return raw


def stage(source_path, target_path, pin):
    raw=read(source_path)
    if hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError("source pin")
    source=parse(raw,True)
    data=render(project(source))
    target=Path(target_path).absolute()
    with tempfile.TemporaryDirectory(dir=target.parent) as directory:
        tmp=Path(directory)/"new.srt"
        tmp.write_bytes(data)
        r=review(source,parse(read(tmp)))
        if not r["accepted"] or hashlib.sha256(read(source_path)).hexdigest()!=pin:
            raise ValueError("projection receipt")
        os.link(tmp,target)
    return dict(r,output_sha256=hashlib.sha256(data).hexdigest())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source")
    p.add_argument("delivery")
    p.add_argument("--source-sha256",required=True)
    p.add_argument("--project",action="store_true",help="explicitly create a new line-stack SRT")
    args=p.parse_args()
    try:
        if args.project:
            r=stage(args.source,args.delivery,args.source_sha256)
        else:
            raw=read(args.source)
            if hashlib.sha256(raw).hexdigest()!=args.source_sha256:
                raise ValueError("source pin")
            r=review(parse(raw,True),parse(read(args.delivery)))
    except (OSError,ValueError,UnicodeError):
        print(json.dumps({"accepted":False,"error":"invalid evidence"}))
        return 2
    print(json.dumps(r,sort_keys=True))
    return int(not r["accepted"])


if __name__=="__main__":
    raise SystemExit(main())
