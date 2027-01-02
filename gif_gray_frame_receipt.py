"""Review ordered uint8 grayscale-frame evidence from a pinned GIF source."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct

LIMIT=4*1024*1024
def sha(raw):return hashlib.sha256(raw).hexdigest()

def bounded(path):
    with Path(path).open('rb') as f:raw=f.read(LIMIT+1)
    if len(raw)>LIMIT:raise ValueError('input budget')
    return raw

def describe(a):
    return dict(shape=list(a.shape),dtype=str(a.dtype),sha256=sha(a.tobytes(order='C')))

def capture(raw,source_pin,method='v3'):
    if sha(raw)!=source_pin or len(raw)>LIMIT or raw[:6] not in (b'GIF87a',b'GIF89a'):
        raise ValueError('pinned GIF source required')
    if len(raw)<10:raise ValueError('short GIF')
    w,h=struct.unpack_from('<HH',raw,6)
    if not 1<=w<=1024 or not 1<=h<=1024:raise ValueError('bounded GIF dimensions required')
    def records_for(frames):
        records=[]
        for a in frames:
            if len(records)>=1000 or (len(records)+1)*w*h>16000000:raise ValueError('frame budget')
            records.append(describe(a))
        return records
    import imageio.v2 as v2
    import imageio.v3 as v3
    if method=='v3':
        # Explicit Pillow mode for the iterator, not the v2 legacy reader.
        frames=v3.imiter(raw,plugin='pillow',mode='L')
        records=records_for(frames)
    elif method in ('indexed','legacy'):
        with v2.get_reader(raw,format='pillow',pilmode='L') as r:
            records=records_for((r.get_data(i) for i in range(r.get_length())) if method=='indexed' else r)
    else:raise ValueError('unknown capture method')
    return dict(source_sha256=source_pin,frames=records)

def validate(x,approved):
    if not isinstance(x,dict) or set(x)!={'source_sha256','frames'} or not isinstance(x['source_sha256'],str) or not re.fullmatch('[0-9a-f]{64}',x['source_sha256']) or not isinstance(x['frames'],list) or len(x['frames'])>1000 or (approved and not x['frames']):
        raise ValueError('invalid frame roster')
    for f in x['frames']:
        if not isinstance(f,dict) or set(f)!={'shape','dtype','sha256'} or not isinstance(f['shape'],list) or len(f['shape']) not in ((2,) if approved else (2,3)) or any(type(n) is not int or n<1 for n in f['shape']) or not isinstance(f['sha256'],str) or not re.fullmatch('[0-9a-f]{64}',f['sha256']) or not isinstance(f['dtype'],str) or (approved and f['dtype']!='uint8'):
            raise ValueError('invalid frame record')

def review(plan,observed,pin):
    if sha(plan)!=pin:raise ValueError('plan pin mismatch')
    a,b=json.loads(plan),json.loads(observed)
    validate(a,True);validate(b,False)
    if a['source_sha256']!=b['source_sha256']:raise ValueError('source identity differs')
    changed=[i for i in range(max(len(a['frames']),len(b['frames']))) if i>=len(a['frames']) or i>=len(b['frames']) or a['frames'][i]!=b['frames'][i]]
    return dict(matched=not changed,changed_ordinals=changed,expected=len(a['frames']),observed=len(b['frames']))

def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='mode',required=True)
    c=s.add_parser('capture');c.add_argument('gif');c.add_argument('--require-source-sha256',required=True)
    c.add_argument('--method',choices=['v3','indexed','legacy'],default='v3')
    r=s.add_parser('review');r.add_argument('plan');r.add_argument('observed');r.add_argument('--require-plan-sha256',required=True)
    a=p.parse_args()
    try:
        if a.mode=='capture':
            print(json.dumps(capture(bounded(a.gif),a.require_source_sha256,a.method),sort_keys=True));return 0
        result=review(bounded(a.plan),bounded(a.observed),a.require_plan_sha256)
    except (OSError,ValueError,TypeError,KeyError,ImportError,RuntimeError,RecursionError):
        p.exit(2,'GIF frame evidence unavailable\n')
    print(json.dumps(result,sort_keys=True));return int(not result['matched'])
if __name__=='__main__':raise SystemExit(main())
