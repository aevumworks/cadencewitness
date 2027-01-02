"""Pack, verify and extract an explicit sequence of 16-bit static PNG frames."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import struct
import zlib
from apng16_frames import (SIGNATURE,MAX_FILE,CHANNELS,sha,chunk,decoded,
                           plan_shape,encode,inspect,read,unique)


def static_png(raw):
    if not raw.startswith(SIGNATURE) or len(raw)>MAX_FILE:
        raise ValueError("bounded static PNG")
    pos=8;parts=[];size=None;count=0
    colors={v:k for k,v in CHANNELS.items()}
    while pos<len(raw):
        if pos+12>len(raw) or count>=10000:raise ValueError("chunk boundary")
        length,kind=struct.unpack_from(">I4s",raw,pos);start=pos+8;end=start+length
        if end+4>len(raw):raise ValueError("truncated PNG")
        data=raw[start:end];count+=1;pos=end+4
        if zlib.crc32(kind+data)!=struct.unpack_from(">I",raw,end)[0]:
            raise ValueError("chunk CRC")
        if kind==b"IHDR":
            if count!=1 or length!=13:raise ValueError("IHDR")
            w,h,depth,color,co,fi,it=struct.unpack(">IIBBBBB",data)
            if depth!=16 or color not in colors or co or fi or it or not 1<=w<=512 or not 1<=h<=512:
                raise ValueError("bounded 16-bit noninterlaced grayscale/RGB/RGBA")
            size=(w,h,colors[color])
        elif kind==b"IDAT":
            if size is None or not length:raise ValueError("IDAT")
            parts.append(data)
        elif kind==b"IEND":
            if length or pos!=len(raw) or not parts or size is None:
                raise ValueError("incomplete static image")
            return size,decoded(b"".join(parts),*size)
        else:raise ValueError("ancillary or unsupported static chunk")
    raise ValueError("missing IEND")


def static_encode(w,h,c,data):
    stride=w*c*2
    if len(data)!=h*stride:raise ValueError("sample length")
    scan=b"".join(b"\x00"+data[i:i+stride] for i in range(0,len(data),stride))
    raw=(SIGNATURE+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,16,CHANNELS[c],0,0,0))
         +chunk(b"IDAT",zlib.compress(scan))+chunk(b"IEND",b""))
    if static_png(raw)!=((w,h,c),data):raise RuntimeError("static readback")
    return raw


def load_sequence(plan_path,pin):
    source=read(plan_path,1024*1024)
    if sha(source)!=pin:raise ValueError("approved sequence pin")
    plan=json.loads(source,object_pairs_hook=unique)
    if type(plan)is not dict or plan.get("format")!="png16-sequence-v1":
        raise ValueError("explicit static PNG sequence plan")
    raw_plan={k:v for k,v in plan.items() if k!="format"}
    _,expected=plan_shape(raw_plan)
    raw_plan={**raw_plan,"frames":[dict(row) for row in raw_plan["frames"]]}
    frames=[]
    for row in raw_plan["frames"]:
        raw=read(plan_path.parent/row["name"],MAX_FILE)
        if sha(raw)!=row["sha256"]:raise ValueError("source PNG digest differs")
        shape,samples=static_png(raw)
        if shape!=(expected["width"],expected["height"],expected["channels"]):
            raise ValueError("source geometry differs")
        row["sha256"]=sha(samples)
        f=Fraction(*row["delay"]);row["delay"]=[f.numerator,f.denominator]
        frames.append(samples)
    return raw_plan,frames


def extract(source,pin,directory):
    raw=read(source,MAX_FILE)
    if sha(raw)!=pin:raise ValueError("approved APNG source pin")
    observed,samples=inspect(raw,return_samples=True)
    w,h,c=(observed[k] for k in ("width","height","channels"))
    outputs=[];rows=[]
    for i,(sample,frame) in enumerate(zip(samples,observed["frames"])):
        content=static_encode(w,h,c,sample)
        name=f"frame-{i:04d}.png"
        fraction=Fraction(frame["delay_seconds"])
        rows.append({"name":name,"sha256":sha(content),"delay":[fraction.numerator,fraction.denominator]})
        outputs.append((name,content))
    generated={"format":"png16-sequence-v1","width":w,"height":h,"channels":c,
               "plays":observed["plays"],"frames":rows}
    plan_shape({k:v for k,v in generated.items() if k!="format"})
    data=(json.dumps(generated,indent=2,sort_keys=True)+"\n").encode()
    outputs.append(("generated-sequence.json",data))
    directory.mkdir(exist_ok=False)
    for name,content in outputs:
        with (directory/name).open("xb") as f:f.write(content)
        if read(directory/name,MAX_FILE)!=content:raise ValueError("delivery readback")
    rebuilt,decoded_frames=load_sequence(directory/"generated-sequence.json",sha(data))
    if inspect(encode(rebuilt,decoded_frames))!=observed:
        raise RuntimeError("independent extraction acceptance")
    return {"match":True,"source_sha256":pin,"generated_plan_sha256":sha(data),
            "frames":len(samples)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="operation",required=True)
    for mode in ("pack","verify"):
        a=sub.add_parser(mode);a.add_argument("plan",type=Path);a.add_argument("apng",type=Path)
        a.add_argument("--plan-sha256",required=True)
    a=sub.add_parser("unpack");a.add_argument("source",type=Path);a.add_argument("directory",type=Path)
    a.add_argument("--source-sha256",required=True)
    a=p.parse_args()
    try:
        if a.operation=="unpack":
            result=extract(a.source,a.source_sha256,a.directory)
        else:
            plan,frames=load_sequence(a.plan,a.plan_sha256)
            _,expected=plan_shape(plan)
            if a.operation=="pack":
                proposed=encode(plan,frames)
                if inspect(proposed)!=expected:raise RuntimeError("before write receipt")
                with a.apng.open("xb") as f:f.write(proposed)
            data=read(a.apng,MAX_FILE);observed=inspect(data)
            result={"match":observed==expected,"apng_sha256":sha(data),"observed":observed}
    except (OSError,ValueError,RuntimeError,TypeError,RecursionError,zlib.error):
        p.exit(2,"16-bit PNG sequence evidence unavailable or failed; inspect any partial new result\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["match"])

if __name__=="__main__":
    raise SystemExit(main())
