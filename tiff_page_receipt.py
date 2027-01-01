"""Review ordinary grayscale TIFF pages against a pinned source frame plan."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re

MAX_BYTES=32*1024*1024
MAX_FRAMES=512
PHOTOMETRIC={'miniswhite':0,'minisblack':1}


def validate(plan):
    if type(plan) is not dict or set(plan)!={'height','width','dtype','photometric','frames'}:raise ValueError('explicit frame plan required')
    h,w=plan['height'],plan['width'];dtype=plan['dtype'];frames=plan['frames']
    if (type(h) is not int or type(w) is not int or not 1<=h<=8192 or not 1<=w<=8192 or dtype not in ('uint8','uint16')
        or plan['photometric'] not in PHOTOMETRIC or type(frames) is not list or not 1<=len(frames)<=MAX_FRAMES
        or h*w*len(frames)*(1 if dtype=='uint8' else 2)>MAX_BYTES):raise ValueError('bounded grayscale frame plan required')
    if any(type(x) is not str or not re.fullmatch(r'[0-9a-f]{64}',x) for x in frames):raise ValueError('explicit ordered pixel digests required')


def frame_hash(array,dtype):
    return hashlib.sha256(array.astype('<u1' if dtype=='uint8' else '<u2',copy=False).tobytes(order='C')).hexdigest()


def review(raw,plan):
    import tifffile
    validate(plan)
    if type(raw) is not bytes or not 0<len(raw)<=MAX_BYTES:raise ValueError('bounded TIFF bytes required')
    h,w=plan['height'],plan['width'];expected=plan['frames'];bad=[]
    with tifffile.TiffFile(io.BytesIO(raw)) as tif:
        count=len(tif.pages)
        if count>MAX_FRAMES:raise ValueError('page count budget')
        for i,page in enumerate(tif.pages):
            if i>=len(expected):break
            if (page.samplesperpixel!=1 or tuple(page.shape)!=(h,w) or page.dtype.name!=plan['dtype']
                or int(page.photometric)!=PHOTOMETRIC[plan['photometric']]):
                bad.append({'index':i,'reason':'page geometry or sample declaration'});continue
            decoded=page.asarray()
            if decoded.shape!=(h,w) or decoded.dtype.name!=plan['dtype'] or frame_hash(decoded,plan['dtype'])!=expected[i]:
                bad.append({'index':i,'reason':'decoded pixel identity'})
    return {'accepted':count==len(expected) and not bad,'expected_pages':len(expected),'observed_pages':count,
            'different_pages':bad,'file_sha256':hashlib.sha256(raw).hexdigest()}


def bounded(path,limit):
    with Path(path).open('rb') as stream:raw=stream.read(limit+1)
    if len(raw)>limit:raise ValueError('byte budget')
    return raw


def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError('duplicate plan key')
        out[k]=v
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('plan');p.add_argument('tiff');p.add_argument('--require-plan-sha256',required=True);a=p.parse_args()
    try:
        pin=bounded(a.plan,65536)
        if hashlib.sha256(pin).hexdigest()!=a.require_plan_sha256:raise ValueError('approved plan digest mismatch')
        r=review(bounded(a.tiff,MAX_BYTES),json.loads(pin,object_pairs_hook=unique))
    except (ValueError,TypeError,OSError,ImportError,KeyError,AttributeError,RecursionError):
        print(json.dumps({'status':'unavailable'}));return 2
    print(json.dumps(r,sort_keys=True));return 0 if r['accepted'] else 1

if __name__=='__main__':raise SystemExit(main())
