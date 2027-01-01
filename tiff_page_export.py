"""Deliver a verified grayscale NPY stack as an ordinary multi-page TIFF."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile

from tiff_page_receipt import MAX_BYTES,bounded,frame_hash,review,unique,validate


def load_npy(raw,plan):
    import numpy as np
    validate(plan)
    stream=io.BytesIO(raw)
    version=np.lib.format.read_magic(stream)
    if version==(1,0):header=np.lib.format.read_array_header_1_0(stream,max_header_size=4096)
    elif version==(2,0):header=np.lib.format.read_array_header_2_0(stream,max_header_size=4096)
    else:raise ValueError('NPY version 1 or 2 required')
    shape,fortran,dtype=header
    expected=(len(plan['frames']),plan['height'],plan['width'])
    if shape!=expected or dtype.name!=plan['dtype'] or dtype.hasobject:
        raise ValueError('approved NPY geometry and unsigned integer dtype required')
    payload=raw[stream.tell():]
    if len(payload)!=expected[0]*expected[1]*expected[2]*dtype.itemsize:raise ValueError('exact NPY payload length required')
    return np.frombuffer(payload,dtype=dtype).reshape(expected,order='F' if fortran else 'C')


def encode(stack,plan):
    import numpy as np
    import tifffile
    validate(plan)
    if (type(stack) is not np.ndarray or stack.shape!=(len(plan['frames']),plan['height'],plan['width'])
            or stack.dtype.name!=plan['dtype']):raise ValueError('approved unsigned grayscale stack required')
    snapshot=np.array(stack,dtype='<u1' if plan['dtype']=='uint8' else '<u2',order='C',copy=True)
    if [frame_hash(f,plan['dtype']) for f in snapshot]!=plan['frames']:
        raise ValueError('source frame digest mismatch')
    out=io.BytesIO();tifffile.imwrite(out,snapshot,photometric=plan['photometric'])
    raw=out.getvalue();report=review(raw,plan)
    if not report['accepted']:raise ValueError('actual TIFF pages failed acceptance')
    return raw,report


def publish(path,raw):
    target=Path(path);fd,name=tempfile.mkstemp(dir=target.parent,prefix='.tiff-page-');staged=Path(name)
    try:
        with os.fdopen(fd,'wb') as stream:stream.write(raw)
        if staged.read_bytes()!=raw:raise OSError('staged TIFF differs')
        os.link(staged,target) # Exclusive publication of fully verified bytes.
    finally:staged.unlink(missing_ok=True)


def deliver(source,plan_path,pin,target):
    p=bounded(plan_path,65536)
    if hashlib.sha256(p).hexdigest()!=pin:raise ValueError('approved plan digest mismatch')
    plan=json.loads(p,object_pairs_hook=unique)
    source_raw=bounded(source,MAX_BYTES+8192)
    stack=load_npy(source_raw,plan)
    raw,report=encode(stack,plan);publish(target,raw)
    return {**report,'approved_sha256':pin,'source_sha256':hashlib.sha256(source_raw).hexdigest()}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source_npy');p.add_argument('plan');p.add_argument('--require-plan-sha256',required=True);p.add_argument('--out',required=True);a=p.parse_args()
    try:r=deliver(a.source_npy,a.plan,a.require_plan_sha256,a.out)
    except (ValueError,TypeError,OSError,EOFError,ImportError,KeyError,AttributeError,RecursionError):
        print(json.dumps({'status':'unavailable'}));return 2
    print(json.dumps(r,sort_keys=True));return 0

if __name__=='__main__':raise SystemExit(main())
