"""Compare exact speaker-mask declarations and PCM bytes in bounded extensible WAV files."""
import argparse,hashlib,json,struct
from pathlib import Path

PCM_GUID=bytes.fromhex('0100000000001000800000aa00389b71')
LIMIT=64*1024*1024


def inventory(path,pin=None):
    with Path(path).open('rb') as f:raw=f.read(LIMIT+1)
    if not 12<=len(raw)<=LIMIT or raw[:4]!=b'RIFF' or raw[8:12]!=b'WAVE' or struct.unpack_from('<I',raw,4)[0]+8!=len(raw):raise ValueError('complete bounded RIFF WAV required')
    if pin is not None and hashlib.sha256(raw).hexdigest()!=pin:raise ValueError('approved source digest mismatch')
    at=12;chunks={};count=0
    while at<len(raw):
        count+=1
        if count>256 or at+8>len(raw):raise ValueError('bounded complete chunks')
        tag,n=struct.unpack_from('<4sI',raw,at);end=at+8+n
        if end+(n%2)>len(raw):raise ValueError('chunk extent')
        if tag in (b'fmt ',b'data'):
            if tag in chunks:raise ValueError('ambiguous format or data')
            chunks[tag]=raw[at+8:end]
        at=end+(n%2)
    f=chunks.get(b'fmt ',b'');data=chunks.get(b'data',b'')
    if len(f)!=40:raise ValueError('explicit extensible format required')
    tag,ch,rate,byte_rate,align,bits,extra,valid,mask=struct.unpack_from('<HHIIHHHHI',f)
    if tag!=0xfffe or extra!=22 or f[24:]!=PCM_GUID or bits!=16 or valid!=16 or not 1<=ch<=18 or not 8000<=rate<=192000 or align!=2*ch or byte_rate!=rate*align or not mask or mask&~0x3ffff or mask.bit_count()!=ch or not data or len(data)%align:raise ValueError('bounded explicit PCM16 layout required')
    return {'channels':ch,'sample_rate':rate,'frames':len(data)//align,'speaker_mask':mask,'pcm_sha256':hashlib.sha256(data).hexdigest()}


def review(reference,candidate,pin):
    a=inventory(reference,pin);b=inventory(candidate);mask=a['speaker_mask']==b['speaker_mask'];samples=a['pcm_sha256']==b['pcm_sha256'];shape=all(a[k]==b[k] for k in ('channels','sample_rate','frames'))
    return {'matches':mask and samples and shape,'speaker_mask_matches':mask,'pcm_bytes_match':samples,'sample_shape_matches':shape,'approved_mask':a['speaker_mask'],'received_mask':b['speaker_mask'],'scope':'extensible_pcm16_layout_and_exact_payload'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('approved');p.add_argument('received');p.add_argument('--require-approved-sha256',required=True);a=p.parse_args()
    try:r=review(a.approved,a.received,a.require_approved_sha256)
    except (OSError,ValueError,TypeError,struct.error):p.exit(2,'WAV layout evidence unavailable\n')
    print(json.dumps(r,sort_keys=True));return int(not r['matches'])
if __name__=='__main__':raise SystemExit(main())
