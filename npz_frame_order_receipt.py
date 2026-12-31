"""Read-only NPZ frame order acceptance for a bounded uint8 frame roster."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile,ZipFile

LIMIT=64*1024*1024

def digest(frame):
    import numpy as np
    a=np.asarray(frame)
    if (a.dtype!=np.dtype("uint8") or a.ndim not in (2,3)
            or (a.ndim==3 and a.shape[-1] not in (3,4)) or a.size>LIMIT or not a.size):
        raise ValueError("bounded uint8 grayscale/RGB/RGBA frame required")
    return {"shape":list(a.shape),"sha256":hashlib.sha256(a.tobytes(order="C")).hexdigest()}

def read(path,bound=LIMIT):
    with Path(path).open("rb") as f:raw=f.read(bound+1)
    if len(raw)>bound:raise ValueError("input byte budget")
    return raw

def validate(plan):
    if type(plan) is not dict or set(plan)!={"frames"} or type(plan["frames"]) is not list or not 1<=len(plan["frames"])<=2048:
        raise ValueError("explicit ordered frame roster required")
    total=0
    for row in plan["frames"]:
        if type(row) is not dict or set(row)!={"shape","sha256"}:raise ValueError("frame declaration required")
        shape=row["shape"];h=row["sha256"]
        if (type(shape) is not list or len(shape) not in (2,3) or any(type(n) is not int or not 1<=n<=16384 for n in shape)
                or (len(shape)==3 and shape[-1] not in (3,4)) or type(h) is not str or len(h)!=64 or any(c not in "0123456789abcdef" for c in h)):
            raise ValueError("invalid frame declaration")
        size=1
        for n in shape:size*=n
        total+=size
        if total>LIMIT:raise ValueError("frame budget")
    return plan["frames"]

def named(raw,expected):
    import numpy as np
    if type(raw) is not bytes or len(raw)>LIMIT:raise ValueError("archive byte budget")
    names=[f"arr_{i}" for i in range(len(expected))]
    wanted={n+".npy" for n in names}
    # No extraction, no object arrays or arbitrary archive members.
    with ZipFile(BytesIO(raw)) as z:
        infos=z.infolist()
        if len(infos)!=len(wanted) or {i.filename for i in infos}!=wanted or sum(i.file_size for i in infos)>LIMIT+len(infos)*1024:
            raise ValueError("bounded canonical frame keys required")
    with np.load(BytesIO(raw),allow_pickle=False) as archive:
        return [digest(archive[n]) for n in names]

def review(raw,plan):
    import imageio.v2 as imageio
    expected=validate(plan)
    source=named(raw,expected)
    wrong_source=[i for i,(a,b) in enumerate(zip(expected,source)) if a!=b]
    if wrong_source:
        return {"match":False,"source_match":False,"source_wrong_positions":wrong_source,"reader_checked":False,"reader_wrong_positions":[]}
    # Legacy NPZ plugin requires a pathname. Give it a private snapshot,
    # not a mutable original path. No original file is modified.
    with TemporaryDirectory() as d:
        p=Path(d)/"frames.npz";p.write_bytes(raw)
        observed=[digest(a) for a in imageio.mimread(p,format="NPZ")]
    wrong=[i for i,(a,b) in enumerate(zip(expected,observed)) if a!=b]
    wrong.extend(range(min(len(expected),len(observed)),max(len(expected),len(observed))))
    return {"match":not wrong,"source_match":True,"source_wrong_positions":[],"reader_checked":True,
            "reader_wrong_positions":wrong,"read_count":len(observed),"expected_count":len(expected)}

def unique(pairs):
    out={}
    for key,value in pairs:
        if key in out:raise ValueError("duplicate plan field")
        out[key]=value
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("archive");p.add_argument("plan");p.add_argument("--plan-sha256",required=True);a=p.parse_args()
    try:
        raw=read(a.plan,1024*1024)
        if hashlib.sha256(raw).hexdigest()!=a.plan_sha256:raise ValueError("plan pin")
        result=review(read(a.archive),json.loads(raw.decode("utf8"),object_pairs_hook=unique))
    except (ImportError,ValueError,TypeError,OSError,KeyError,BadZipFile,RuntimeError,RecursionError):p.exit(2,"NPZ evidence unavailable\n")
    print(json.dumps(result,sort_keys=True));return int(not result["match"])
if __name__=="__main__":raise SystemExit(main())
