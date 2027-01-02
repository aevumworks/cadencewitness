"""Decode trusted bounded APNG and exclusively publish raw alpha-checked RGBA."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zlib
import struct

sys.path.insert(0,str(Path(__file__).resolve().parent))
from apng_alpha_receipt import source_alpha,review,MAX_BYTES,MAX_PIXELS


def pinned_source(path):
    path=Path(path)
    if path.is_symlink() or not path.is_file():raise ValueError("local regular source required")
    with path.open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("source byte budget")
    return raw


def decode(raw,ffmpeg,staged,metadata):
    count=metadata["played_frame_count"]
    with tempfile.TemporaryDirectory() as folder:
        frozen=Path(folder)/"source.png";frozen.write_bytes(raw)
        args=[ffmpeg,"-nostdin","-hide_banner","-loglevel","error","-y",
              "-protocol_whitelist","file,pipe","-f","apng","-ignore_loop","1","-i",str(frozen),
              "-map","0:v:0","-an","-sn","-dn","-frames:v",str(count+1),
              "-fps_mode","passthrough","-pix_fmt","rgba","-f","rawvideo",str(staged)]
        subprocess.run(args,check=True,capture_output=True,timeout=30)


def publish(source,raw,staged,output):
    with staged.open("rb") as f:data=f.read(MAX_PIXELS*4+1)
    result=review(raw,data)
    if not result["accepted"]:
        return dict(result,published=False)
    if pinned_source(source)!=raw:raise ValueError("source changed")
    with staged.open("r+b") as f:os.fsync(f.fileno())
    os.link(staged,output)
    return dict(result,published=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source");p.add_argument("output");p.add_argument("--source-sha256",required=True)
    p.add_argument("--ffmpeg",default=os.environ.get("FFMPEG","ffmpeg"))
    a=p.parse_args();temp=None
    try:
        raw=pinned_source(a.source)
        if hashlib.sha256(raw).hexdigest()!=a.source_sha256:raise ValueError("source pin")
        metadata,_=source_alpha(raw) # fail on unsupported profile before native decoder runs
        output=Path(a.output)
        if output.exists() or output.is_symlink():raise ValueError("output exists")
        with tempfile.NamedTemporaryFile(dir=output.parent,delete=False) as f:temp=Path(f.name)
        decode(raw,a.ffmpeg,temp,metadata)
        result=publish(a.source,raw,temp,output)
        print(json.dumps(result,sort_keys=True));return int(not result["published"])
    except (OSError,ValueError,TypeError,KeyError,zlib.error,struct.error,RecursionError,subprocess.SubprocessError):
        print(json.dumps({"published":False,"error":"unsupported, invalid or unavailable evidence"}));return 2
    finally:
        if temp is not None:temp.unlink(missing_ok=True)

if __name__=="__main__":raise SystemExit(main())
