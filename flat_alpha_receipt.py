"""Check an independently approved flat-color alpha composite using raw synthetic/local pixels."""
import argparse,hashlib,json,math,struct
from pathlib import Path
MAX_PIXELS=4_194_304
def pin(data):return hashlib.sha256(data).hexdigest()
def unique(pairs):
    o={}
    for k,v in pairs:
        if k in o:raise ValueError("duplicate plan key")
        o[k]=v
    return o
def plan(raw,digest):
    if type(raw) is not bytes or not 1<=len(raw)<=8192 or pin(raw)!=digest:raise ValueError("approved plan digest")
    p=json.loads(raw.decode("utf8"),object_pairs_hook=unique)
    required={"frame","mask","offset","foreground","background","mask_sha256","tolerance"}
    if type(p) is not dict or set(p)!=required:raise ValueError("approved rectangle and colors required")
    for label,size in (("frame",2),("mask",2),("offset",2),("foreground",3),("background",3)):
        v=p[label]
        if type(v) is not list or len(v)!=size or any(type(x) is not int for x in v):raise ValueError("exact integer geometry/colors")
    fw,fh=p["frame"];mw,mh=p["mask"];x,y=p["offset"]
    if not 1<=fw*fh<=MAX_PIXELS or not 1<=mw<=fw<=4096 or not 1<=mh<=fh<=4096 or not 0<=x<=fw-mw or not 0<=y<=fh-mh:raise ValueError("bounded mask placement")
    if any(not 0<=c<=255 for c in p["foreground"]+p["background"]) or type(p["tolerance"]) is not int or p["tolerance"] not in (0,1):raise ValueError("bounded RGB and tolerance")
    if type(p["mask_sha256"]) is not str or len(p["mask_sha256"])!=64:raise ValueError("mask digest")
    return p
def review(approved,approved_pin,mask,delivered):
    p=plan(approved,approved_pin)
    fw,fh=p["frame"];mw,mh=p["mask"];x,y=p["offset"]
    if type(mask) is not bytes or len(mask)!=mw*mh*4 or pin(mask)!=p["mask_sha256"] or type(delivered) is not bytes or len(delivered)!=fw*fh*3:raise ValueError("approved byte identity/dimensions")
    if any(not math.isfinite(a) or not 0<=a<=1 for (a,) in struct.iter_unpack("<f",mask)):raise ValueError("nonfinite or out-of-range approved alpha")
    read_alpha=struct.Struct("<f").unpack_from
    fg,bg=p["foreground"],p["background"];tol=p["tolerance"]
    changed=0;outside=0;max_error=0.
    for row in range(fh):
        for col in range(fw):
            a=read_alpha(mask,((row-y)*mw+col-x)*4)[0] if y<=row<y+mh and x<=col<x+mw else 0.
            actual=delivered[(row*fw+col)*3:(row*fw+col)*3+3]
            expected=[a*fc+(1-a)*bc for fc,bc in zip(fg,bg)]
            err=max(abs(c-e) for c,e in zip(actual,expected))
            max_error=max(max_error,err)
            changed+=err>tol+1e-9
            outside+=any(c<min(f,b)-tol or c>max(f,b)+tol for c,f,b in zip(actual,fg,bg))
    return {"matched":changed==0,"different_pixels":changed,"out_of_convex_bounds_pixels":outside,"max_absolute_channel_error":round(max_error,8),"pixels":fw*fh,"approved_sha256":approved_pin,"delivery_sha256":pin(delivered),"scope":"flat RGB8 foreground/background, approved positioned float32 alpha, straight per-channel blend; no rotation/rasterization validation or color-management claim"}
def read(path,limit):
    with path.open("rb") as f:b=f.read(limit+1)
    if len(b)>limit:raise ValueError("byte budget")
    return b
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("approved","mask","delivered"):p.add_argument(name,type=Path)
    p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:r=review(read(a.approved,8192),a.require_approved_sha256,read(a.mask,MAX_PIXELS*4),read(a.delivered,MAX_PIXELS*3))
    except (OSError,ValueError,TypeError,OverflowError,RecursionError):p.exit(2,"flat alpha evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
