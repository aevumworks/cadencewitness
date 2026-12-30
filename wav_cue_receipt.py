"""Compare explicit ordinary PCM16 RIFF cue positions and exact PCM data."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

LIMIT = 64 * 1024 * 1024


def read_pcm_chunks(path, pin=None, selected=()):
    with Path(path).open("rb") as f:
        raw = f.read(LIMIT+1)
    if (not 12 <= len(raw) <= LIMIT or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE"
            or struct.unpack_from("<I", raw, 4)[0]+8 != len(raw)):
        raise ValueError("bounded complete RIFF WAV required")
    if pin is not None and hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError("approved digest mismatch")
    at = 12; chunks = {}; count = 0
    while at < len(raw):
        count += 1
        if count > 256 or at+8 > len(raw):
            raise ValueError("invalid chunk roster")
        tag, size = struct.unpack_from("<4sI", raw, at)
        end = at+8+size
        if end+(size%2) > len(raw):
            raise ValueError("invalid chunk extent")
        if tag in (b"fmt ", b"data", *selected):
            if tag in chunks:
                raise ValueError("duplicate selected chunk")
            chunks[tag] = raw[at+8:end]
        at=end+(size%2)
    fmt = chunks.get(b"fmt ", b"")
    if len(fmt) not in (16,18) or (len(fmt)==18 and fmt[16:]!=b"\0\0"):
        raise ValueError("ordinary PCM format required")
    tag,ch,rate,byte_rate,align,bits=struct.unpack_from("<HHIIHH",fmt)
    data=chunks.get(b"data", b"")
    if tag!=1 or bits!=16 or not 1<=ch<=2 or not 8000<=rate<=192000 or align!=2*ch or byte_rate!=rate*align or not data or len(data)%align:
        raise ValueError("bounded ordinary mono/stereo PCM16 required")
    frames=len(data)//align
    return {"channels":ch,"sample_rate":rate,"frames":frames,
            "pcm_sha256":hashlib.sha256(data).hexdigest()}, chunks


def inventory(path, pin=None):
    pcm, chunks = read_pcm_chunks(path, pin, (b"cue ",))
    frames = pcm["frames"]
    cues={}
    if b"cue " in chunks:
        block=chunks[b"cue "]
        if len(block)<4:
            raise ValueError("invalid cue size")
        n=struct.unpack_from("<I",block)[0]
        if n>1024 or len(block)!=4+24*n:
            raise ValueError("invalid cue roster")
        for ident,pos,target,start,blockstart,offset in struct.iter_unpack("<II4sIII",block[4:]):
            # Only direct sample offsets into a single data chunk. Position is
            # separately retained; no playlist or compressed-block semantics.
            if ident in cues or target!=b"data" or start or blockstart or offset>=frames:
                raise ValueError("unsupported or ambiguous cue")
            cues[ident]={"id":ident,"position":pos,"sample_offset":offset}
    return {**pcm,"cues":cues}


def review(reference, candidate, pin):
    a,b=inventory(reference,pin),inventory(candidate)
    if not a["cues"]:
        raise ValueError("explicit reference cues required")
    shape=all(a[k]==b[k] for k in ("channels","sample_rate","frames"))
    samples=a["pcm_sha256"]==b["pcm_sha256"]
    cues=a["cues"]==b["cues"]
    return {"scope":"ordinary_pcm16_direct_riff_cues","matches":shape and samples and cues,
            "sample_shape_matches":shape,"pcm_bytes_match":samples,"cue_positions_match":cues,
            "missing_ids":sorted(a["cues"].keys()-b["cues"].keys()),
            "extra_ids":sorted(b["cues"].keys()-a["cues"].keys()),
            "changed_ids":sorted(k for k in a["cues"].keys()&b["cues"].keys() if a["cues"][k]!=b["cues"][k])}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved"); p.add_argument("received"); p.add_argument("--require-approved-sha256",required=True)
    a=p.parse_args()
    try:r=review(a.approved,a.received,a.require_approved_sha256)
    except (OSError,ValueError,TypeError,struct.error):p.exit(2,"WAV cue evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])


if __name__=="__main__":raise SystemExit(main())
