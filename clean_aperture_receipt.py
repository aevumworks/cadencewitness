"""Read exact selected single-video MP4 sample-entry clean-aperture declarations."""
import argparse,hashlib,json,os,struct
from fractions import Fraction
from pathlib import Path
from mp4_layout_receipt import review as layout
MAX_MOOV=16*1024*1024
MAX_BOXES=10000

def boxes(data,begin,end):
    pos=begin;count=0
    while pos<end:
        count+=1
        if count>MAX_BOXES or end-pos<8:raise ValueError("box budget or truncated header")
        size,kind=struct.unpack_from(">I4s",data,pos);hdr=8
        if size==1:
            if end-pos<16:raise ValueError("truncated extended header")
            size=struct.unpack_from(">Q",data,pos+8)[0];hdr=16
        if kind==b"uuid" or not hdr<=size<=end-pos:raise ValueError("unsupported box")
        yield (kind,pos+hdr,pos+size)
        pos+=size
    if pos!=end:raise ValueError("box boundary")

def one(data,span,kind):
    items=[x for x in boxes(data,*span) if x[0]==kind]
    if len(items)!=1:raise ValueError("missing or ambiguous required box")
    return items[0][1:]

def inspect_moov(data):
    movie=one(data,(0,len(data)),b"moov")
    videos=[]
    for kind,s,e in boxes(data,*movie):
        if kind!=b"trak":continue
        media=one(data,(s,e),b"mdia");handler=one(data,media,b"hdlr")
        if handler[1]-handler[0]<12:raise ValueError("truncated handler")
        if data[handler[0]+8:handler[0]+12]==b"vide":videos.append(media)
    if len(videos)!=1:raise ValueError("one ordinary video track required")
    table=one(data,one(data,videos[0],b"minf"),b"stbl")
    stsd=one(data,table,b"stsd");start,end=stsd
    if end-start<8 or data[start:start+4]!=b"\0"*4 or struct.unpack_from(">I",data,start+4)[0]!=1:raise ValueError("one version-zero sample entry required")
    entries=list(boxes(data,start+8,end))
    if len(entries)!=1 or entries[0][0] not in (b"avc1",b"avc3",b"hvc1",b"hev1"):raise ValueError("unsupported visual sample entry")
    kind,s,e=entries[0]
    if e-s<78:raise ValueError("truncated visual sample entry")
    w,h=struct.unpack_from(">HH",data,s+24)
    if not w or not h:raise ValueError("invalid coded dimensions")
    children=list(boxes(data,s+78,e));clap=[(a,b) for k,a,b in children if k==b"clap"]
    if len(clap)>1:raise ValueError("ambiguous clean aperture")
    declaration=None
    if clap:
        a,b=clap[0]
        if b-a!=32:raise ValueError("invalid clap size")
        wn,wd,hn,hd,xn,xd,yn,yd=struct.unpack_from(">IIIIiIiI",data,a)
        if not (wn and hn and wd and hd and xd and yd):raise ValueError("invalid zero numerator or denominator")
        declaration={"width":str(Fraction(wn,wd)),"height":str(Fraction(hn,hd)),
                     "horizontal_offset":str(Fraction(xn,xd)),"vertical_offset":str(Fraction(yn,yd))}
    return {"sample_entry":kind.decode("ascii"),"coded_width":w,"coded_height":h,"clean_aperture":declaration}

def inspect(path):
    path=Path(path)
    def stamp(st):return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns
    before=stamp(path.stat());l=layout(path)
    size=l["movie_end"]-l["movie_offset"]
    if size>MAX_MOOV:raise ValueError("movie box budget")
    with path.open("rb") as f:
        if stamp(os.fstat(f.fileno()))!=before:raise ValueError("file changed")
        f.seek(l["movie_offset"]);data=f.read(size)
        if len(data)!=size or stamp(os.fstat(f.fileno()))!=before or stamp(path.stat())!=before:raise ValueError("file changed")
    return inspect_moov(data)

SCOPE="single_video_sample_entry_clean_aperture_declaration"
def compare(expected,observed):
    if not isinstance(expected,dict) or set(expected)!={"scope","sample_entry","coded_width","coded_height","clean_aperture"} or expected.get("scope")!=SCOPE or expected.get("sample_entry") not in ("avc1","avc3","hvc1","hev1"):
        raise ValueError("invalid aperture contract")
    if any(type(expected.get(k)) is not int or not 1<=expected[k]<=65535 for k in ("coded_width","coded_height")):raise ValueError("invalid dimensions")
    c=expected["clean_aperture"]
    if c is not None:
        if not isinstance(c,dict) or set(c)!={"width","height","horizontal_offset","vertical_offset"}:raise ValueError("invalid clean aperture")
        for k,v in c.items():
            if not isinstance(v,str) or len(v)>64 or str(Fraction(v))!=v or k in ("width","height") and Fraction(v)<=0:raise ValueError("invalid rational")
    actual={"scope":SCOPE,**observed}
    return {"scope":SCOPE,"matched":expected==actual,"expected":expected,"observed":actual}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("mp4",type=Path)
    p.add_argument("--contract",type=Path);p.add_argument("--require-contract-sha256")
    a=p.parse_args()
    try:
        r=inspect(a.mp4)
        if a.contract:
            with a.contract.open("rb") as f:raw=f.read(128*1024+1)
            if len(raw)>128*1024 or hashlib.sha256(raw).hexdigest()!=a.require_contract_sha256:raise ValueError("contract pin mismatch")
            result=compare(json.loads(raw),r)
        else:
            if a.require_contract_sha256 is not None:raise ValueError("missing contract")
            result={"scope":SCOPE,**r}
    except (ValueError,OSError,struct.error,ZeroDivisionError,TypeError):p.exit(2,"Unavailable clean-aperture declaration evidence\n")
    print(json.dumps(result,sort_keys=True))
    return int(result.get("matched") is False)
if __name__=="__main__":raise SystemExit(main())
