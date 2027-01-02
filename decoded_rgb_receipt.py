"""Read-only exact source RGB24 versus decoded RGB24 channel tolerance receipt."""
import argparse
import hashlib
import json
from pathlib import Path

MAX_BYTES=64*1024*1024


def read(path,size):
    with Path(path).open("rb") as file:
        raw=file.read(size+1)
    if len(raw)!=size:
        raise ValueError("RGB byte roster")
    return raw


def review(expected,observed,limit):
    if (type(limit) is not int or not 0<=limit<=255 or type(expected) is not bytes
            or type(observed) is not bytes or len(expected)!=len(observed)
            or not len(expected) or len(expected)%3 or len(expected)>MAX_BYTES):
        raise ValueError("RGB profile")
    maximum=0;channels=0;pixels=0
    for i in range(0,len(expected),3):
        d=[abs(expected[i+j]-observed[i+j]) for j in range(3)]
        maximum=max(maximum,*d)
        n=sum(x>limit for x in d)
        channels+=n;pixels+=bool(n)
    return dict(accepted=not pixels,maximum_channel_error=maximum,
                violating_pixels=pixels,violating_channels=channels,pixels=len(expected)//3)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source");p.add_argument("observed")
    p.add_argument("--width",type=int,required=True);p.add_argument("--height",type=int,required=True)
    p.add_argument("--tolerance",type=int,required=True)
    p.add_argument("--source-sha256",required=True)
    a=p.parse_args()
    try:
        size=a.width*a.height*3
        if not 1<=a.width<=8192 or not 1<=a.height<=8192 or size>MAX_BYTES:
            raise ValueError("dimensions")
        raw=read(a.source,size)
        if hashlib.sha256(raw).hexdigest()!=a.source_sha256:
            raise ValueError("source pin")
        r=review(raw,read(a.observed,size),a.tolerance)
    except (OSError,ValueError,TypeError,OverflowError):
        print(json.dumps({"accepted":False,"error":"invalid evidence"}));return 2
    print(json.dumps(r,sort_keys=True));return int(not r["accepted"])


if __name__=="__main__":
    raise SystemExit(main())
