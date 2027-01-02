"""Deliver an exact approved GIF grayscale roster as lossless PNGs in a new ZIP."""
import argparse
import io
import json
import os
from pathlib import Path
import struct
import tempfile
import zlib
from zipfile import ZipFile, ZipInfo, BadZipFile
from gif_gray_frame_receipt import sha,validate,LIMIT,bounded
from apng16_frames import SIGNATURE,chunk

MAX_ARCHIVE=32*1024*1024
MAX_PIXELS=16000000


def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError('duplicate plan key')
        out[k]=v
    return out


def approved(raw,pin):
    if len(raw)>LIMIT or sha(raw)!=pin:raise ValueError('approved plan pin mismatch')
    x=json.loads(raw,object_pairs_hook=unique);validate(x,True)
    if any(max(f['shape'])>1024 for f in x['frames']) or sum(f['shape'][0]*f['shape'][1] for f in x['frames'])>MAX_PIXELS:
        raise ValueError('approved geometry budget')
    return x


def encode_png(w,h,raw):
    if len(raw)!=w*h:raise ValueError('grayscale byte count')
    scan=b''.join(b'\0'+raw[y*w:(y+1)*w] for y in range(h))
    return SIGNATURE+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,0,0,0,0))+chunk(b'IDAT',zlib.compress(scan))+chunk(b'IEND',b'')


def decode_png(raw):
    # Restricted output profile: exactly IHDR, IDAT and IEND, no interlace,
    # one deflate stream and raw scanline filter 0. Verify CRCs independently.
    if raw[:8]!=SIGNATURE or len(raw)>MAX_ARCHIVE:raise ValueError('unsupported PNG')
    pos=8;data=[]
    for expected in (b'IHDR',b'IDAT',b'IEND'):
        if pos+12>len(raw):raise ValueError('truncated PNG')
        n,kind=struct.unpack_from('>I4s',raw,pos)
        end=pos+8+n
        if kind!=expected or end+4>len(raw):raise ValueError('unsupported PNG chunk order')
        content=raw[pos+8:end]
        if zlib.crc32(kind+content)!=struct.unpack_from('>I',raw,end)[0]:
            raise ValueError('PNG checksum')
        data.append(content);pos=end+4
    if pos!=len(raw) or len(data[0])!=13 or data[2]:raise ValueError('PNG envelope')
    w,h,depth,color,comp,filt,interlace=struct.unpack('>IIBBBBB',data[0])
    if not 1<=w<=1024 or not 1<=h<=1024 or (depth,color,comp,filt,interlace)!=(8,0,0,0,0):
        raise ValueError('unsupported grayscale PNG profile')
    limit=(w+1)*h;d=zlib.decompressobj();scan=d.decompress(data[1],limit+1)
    if len(scan)!=limit or not d.eof or d.unconsumed_tail or d.unused_data:raise ValueError('PNG scanline length')
    if any(scan[y*(w+1)]!=0 for y in range(h)):raise ValueError('unsupported PNG filter')
    pixels=b''.join(scan[y*(w+1)+1:(y+1)*(w+1)] for y in range(h))
    return dict(shape=[h,w],dtype='uint8',sha256=sha(pixels))


def filename(i):return f'frame-{i:06d}.png'


def review(raw,plan,pin):
    x=approved(plan,pin)
    if len(raw)>MAX_ARCHIVE:raise ValueError('ZIP byte budget')
    with ZipFile(io.BytesIO(raw)) as z:
        wanted=['approved.json',*[filename(i) for i in range(len(x['frames']))]]
        infos=z.infolist()
        if len(infos)>1001 or sum(i.file_size for i in infos)>MAX_ARCHIVE or len({i.filename for i in infos})!=len(infos):
            raise ValueError('ZIP inventory budget or duplicates')
        # No extraction. Exact ordered membership is part of delivery.
        if z.namelist()!=wanted:return dict(matched=False,reason='member roster')
        if z.read('approved.json')!=plan:return dict(matched=False,reason='plan bytes')
        changed=[i for i,f in enumerate(x['frames']) if decode_png(z.read(filename(i)))!=f]
    return dict(matched=not changed,changed_ordinals=changed,frames=len(x['frames']))


def encode(raw,plan,pin):
    x=approved(plan,pin)
    if len(raw)>LIMIT or sha(raw)!=x['source_sha256'] or raw[:6] not in (b'GIF87a',b'GIF89a') or len(raw)<10:
        raise ValueError('source GIF pin mismatch')
    w,h=struct.unpack_from('<HH',raw,6)
    if not 1<=w<=1024 or not 1<=h<=1024:raise ValueError('GIF geometry budget')
    import imageio.v3 as iio
    out=io.BytesIO()
    with ZipFile(out,'w') as z:
        z.writestr(ZipInfo('approved.json'),plan)
        count=0
        frames=iio.imiter(raw,plugin='pillow',mode='L')
        try:
            for i,a in enumerate(frames):
                if i>=len(x['frames']):raise ValueError('extra source frame')
                pix=a.tobytes(order='C')
                found=dict(shape=list(a.shape),dtype=str(a.dtype),sha256=sha(pix))
                if found!=x['frames'][i]:raise ValueError('source frame does not match approved roster')
                hh,ww=found['shape']
                z.writestr(ZipInfo(filename(i)),encode_png(ww,hh,pix))
                count+=1
        finally:
            frames.close()
        if count!=len(x['frames']):raise ValueError('missing source frame')
    data=out.getvalue();receipt=review(data,plan,pin)
    if not receipt['matched']:raise ValueError('final PNG archive mismatch')
    return data,receipt


def publish(path,raw):
    path=Path(path);fd,name=tempfile.mkstemp(dir=path.parent,prefix='.gif-gray-')
    temporary=Path(name)
    try:
        with os.fdopen(fd,'wb') as f:f.write(raw)
        if temporary.read_bytes()!=raw:raise ValueError('staged readback mismatch')
        os.link(temporary,path)
    finally:temporary.unlink(missing_ok=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('plan');p.add_argument('--require-plan-sha256',required=True)
    sub=p.add_subparsers(dest='mode',required=True)
    e=sub.add_parser('export');e.add_argument('gif');e.add_argument('--out',required=True)
    r=sub.add_parser('review');r.add_argument('archive')
    a=p.parse_args()
    try:
        plan=bounded(a.plan)
        if a.mode=='export':
            data,result=encode(bounded(a.gif),plan,a.require_plan_sha256)
            publish(a.out,data);result['output_sha256']=sha(data)
        else:
            with Path(a.archive).open('rb') as f:raw=f.read(MAX_ARCHIVE+1)
            result=review(raw,plan,a.require_plan_sha256)
    except (OSError,ValueError,TypeError,KeyError,ImportError,BadZipFile,zlib.error,struct.error,RuntimeError,RecursionError):
        p.exit(2,'PNG archive unavailable; no existing output replaced\n')
    print(json.dumps(result,sort_keys=True));return int(not result['matched'])
if __name__=='__main__':raise SystemExit(main())
