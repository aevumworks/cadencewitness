"""Exact bounded 16-bit full-canvas APNG frame packaging and receipt."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import struct
import zlib

SIGNATURE=b"\x89PNG\r\n\x1a\n"
MAX_FILE=32*1024*1024
MAX_PIXELS=16*1024*1024
CHANNELS={1:0,3:2,4:6}
SHA=re.compile(r"[0-9a-f]{64}")
NAME=re.compile(r"[^/\\:\x00]{1,255}")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def chunk(kind,data):
    return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data))


def geometry(w,h,c,n):
    if (any(type(v)is not int for v in (w,h,c,n)) or not 1<=w<=512 or not 1<=h<=512
            or c not in CHANNELS or not 2<=n<=128 or w*h*c*2*n>MAX_PIXELS):
        raise ValueError("bounded 16-bit animation geometry")
    return w*h*c*2


def delay(value):
    if (type(value)is not list or len(value)!=2 or any(type(v)is not int or not 1<=v<=65535 for v in value)):
        raise ValueError("positive 16-bit delay numerator/denominator")
    return str(Fraction(*value))


def plan_shape(plan):
    if type(plan)is not dict or set(plan)!={"width","height","channels","plays","frames"}:
        raise ValueError("explicit geometry and frame roster required")
    rows=plan["frames"]
    if type(rows)is not list:raise ValueError("frame roster")
    w,h,c,n=plan["width"],plan["height"],plan["channels"],len(rows)
    size=geometry(w,h,c,n);plays=plan["plays"]
    if type(plays)is not int or not 0<=plays<=0xffffffff:
        raise ValueError("16-bit animation play count")
    names=set();expected=[]
    for row in rows:
        if type(row)is not dict or set(row)!={"name","sha256","delay"}:
            raise ValueError("explicit frame name, raw digest, and delay")
        name,hashvalue=row["name"],row["sha256"]
        if (type(name)is not str or not NAME.fullmatch(name) or name in (".","..") or name in names
                or type(hashvalue)is not str or not SHA.fullmatch(hashvalue)):
            raise ValueError("unique local frame name and SHA")
        names.add(name);expected.append({"sha256":hashvalue,"delay_seconds":delay(row["delay"])})
    return size,{"width":w,"height":h,"channels":c,"depth":16,"plays":plays,"frames":expected}


def encode(plan,frames):
    size,expected=plan_shape(plan)
    w,h,c=expected["width"],expected["height"],expected["channels"];rowbytes=w*c*2
    if len(frames)!=len(expected["frames"]):raise ValueError("frame count")
    result=[SIGNATURE,chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,16,CHANNELS[c],0,0,0)),
            chunk(b"acTL",struct.pack(">II",len(frames),expected["plays"]))]
    seq=0
    for i,raw in enumerate(frames):
        if type(raw)is not bytes or len(raw)!=size or sha(raw)!=expected["frames"][i]["sha256"]:
            raise ValueError("source frame digest or size")
        num,den=plan["frames"][i]["delay"]
        result.append(chunk(b"fcTL",struct.pack(">IIIIIHHBB",seq,w,h,0,0,num,den,0,0)));seq+=1
        scan=b"".join(b"\x00"+raw[j:j+rowbytes] for j in range(0,size,rowbytes))
        compressed=zlib.compress(scan)
        if i==0:result.append(chunk(b"IDAT",compressed))
        else:
            result.append(chunk(b"fdAT",struct.pack(">I",seq)+compressed));seq+=1
    result.append(chunk(b"IEND",b""))
    data=b"".join(result)
    if len(data)>MAX_FILE:raise ValueError("file budget")
    return data


def paeth(a,b,c):
    p=a+b-c;pa=abs(p-a);pb=abs(p-b);pc=abs(p-c)
    return a if pa<=pb and pa<=pc else b if pb<=pc else c


def decoded(compressed,w,h,c):
    stride=w*c*2;length=(stride+1)*h
    z=zlib.decompressobj()
    raw=z.decompress(compressed,length+1)
    if len(raw)!=length or not z.eof or z.unused_data or z.unconsumed_tail:
        raise ValueError("frame decompression size or stream boundary")
    prior=bytearray(stride);out=[]
    bpp=c*2
    for y in range(h):
        base=y*(stride+1);kind=raw[base];row=bytearray(raw[base+1:base+1+stride])
        if kind>4:raise ValueError("PNG filter")
        if kind:
            for x in range(stride):
                a=row[x-bpp] if x>=bpp else 0;b=prior[x];cc=prior[x-bpp] if x>=bpp else 0
                change=(a if kind==1 else b if kind==2 else (a+b)//2 if kind==3 else paeth(a,b,cc))
                row[x]=(row[x]+change)&255
        out.append(bytes(row));prior=row
    return b"".join(out)


def inspect(raw, *, return_samples=False):
    if not raw.startswith(SIGNATURE) or len(raw)>MAX_FILE:
        raise ValueError("bounded PNG signature")
    pos=8;size=None;declaration=None;seq=0;frames=[];samples=[];parts=[];current=None;controls=0;chunks=0
    def finish():
        if current is None or not parts:raise ValueError("incomplete frame data")
        w,h,c=size
        data=decoded(b"".join(parts),w,h,c)
        frames.append({"sha256":sha(data),"delay_seconds":current})
        if return_samples:samples.append(data)
        parts.clear()
    while pos<len(raw):
        if pos+12>len(raw) or chunks>=10000:raise ValueError("chunk boundary")
        length,kind=struct.unpack_from(">I4s",raw,pos);start=pos+8;end=start+length;chunks+=1
        if end+4>len(raw):raise ValueError("truncated PNG")
        data=raw[start:end];pos=end+4
        if zlib.crc32(kind+data)!=struct.unpack_from(">I",raw,end)[0]:raise ValueError("CRC")
        if kind==b"IHDR":
            if chunks!=1 or length!=13:raise ValueError("IHDR")
            w,h,depth,color,co,fi,it=struct.unpack(">IIBBBBB",data)
            bycolor={v:k for k,v in CHANNELS.items()}
            if depth!=16 or color not in bycolor or co or fi or it:raise ValueError("16-bit noninterlaced profile")
            size=(w,h,bycolor[color])
        elif kind==b"acTL":
            if size is None or declaration is not None or chunks!=2 or length!=8:
                raise ValueError("animation declaration")
            declaration=struct.unpack(">II",data);geometry(*size,declaration[0])
        elif kind==b"fcTL":
            if declaration is None or length!=26 or controls>=declaration[0]:
                raise ValueError("frame control")
            if controls:finish()
            n,w,h,x,y,num,den,dispose,blend=struct.unpack(">IIIIIHHBB",data)
            if n!=seq or (w,h)!=size[:2] or x or y or dispose or blend or not num:
                raise ValueError("full-canvas source-only frame profile")
            controls+=1;seq+=1;current=str(Fraction(num,den or 100))
        elif kind==b"IDAT":
            if controls!=1 or not length:raise ValueError("included first frame data")
            parts.append(data)
        elif kind==b"fdAT":
            if controls<2 or length<5 or struct.unpack_from(">I",data)[0]!=seq:
                raise ValueError("frame data sequence")
            seq+=1;parts.append(data[4:])
        elif kind==b"IEND":
            if length or pos!=len(raw) or declaration is None or controls!=declaration[0]:
                raise ValueError("incomplete animation")
            finish()
            result={"width":size[0],"height":size[1],"channels":size[2],"depth":16,
                    "plays":declaration[1],"frames":frames}
            return (result,samples) if return_samples else result
        else:raise ValueError("ancillary or unsupported chunk")
    raise ValueError("missing IEND")


def read(path,limit):
    with path.open("rb") as f:raw=f.read(limit+1)
    if len(raw)>limit:raise ValueError("byte budget")
    return raw


def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate plan key")
        out[k]=v
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("pack","verify"))
    p.add_argument("plan",type=Path)
    p.add_argument("apng",type=Path)
    p.add_argument("--plan-sha256",required=True)
    a=p.parse_args()
    try:
        raw=read(a.plan,1024*1024)
        if sha(raw)!=a.plan_sha256:raise ValueError("approved plan pin")
        plan=json.loads(raw,object_pairs_hook=unique)
        size,expected=plan_shape(plan)
        if a.mode=="pack":
            data=encode(plan,[read(a.plan.parent/r["name"],size) for r in plan["frames"]])
            if inspect(data)!=expected:raise RuntimeError("prepublication readback")
            with a.apng.open("xb") as f:f.write(data)
        delivered=read(a.apng,MAX_FILE)
        actual=inspect(delivered)
    except (ValueError,TypeError,OSError,RuntimeError,RecursionError,zlib.error):
        p.exit(2,"APNG evidence unavailable or write failed; inspect any partial new output\n")
    result={"match":actual==expected,"observed":actual,"apng_sha256":sha(delivered)}
    print(json.dumps(result,sort_keys=True));return int(not result["match"])


if __name__=="__main__":
    raise SystemExit(main())
