"""Read a narrow GIF Netscape loop declaration without decoding images."""
import argparse
import json
from pathlib import Path
import struct

MAX_BYTES=64*1024*1024
MAX_BLOCKS=1_000_000


def inspect(raw, *, bounded_canvas=False):
    if not isinstance(raw,bytes) or not 13<=len(raw)<=MAX_BYTES:
        raise ValueError("expected bounded GIF bytes")
    header=raw[:6]
    if header not in (b"GIF87a",b"GIF89a"):raise ValueError("unsupported GIF signature")
    w,h,packed=struct.unpack_from("<HHB",raw,6)
    if not w or not h:raise ValueError("invalid logical screen")
    pos=13;blocks=0;frames=0;loop=None

    def take(n):
        nonlocal pos
        if pos+n>len(raw):raise ValueError("truncated GIF block")
        data=raw[pos:pos+n];pos+=n
        return data

    def count():
        nonlocal blocks
        blocks+=1
        if blocks>MAX_BLOCKS:raise ValueError("GIF block budget exceeded")

    def subblocks():
        while True:
            count()
            n=take(1)[0]
            if n==0:return
            take(n)

    def palette(packed):
        if packed&128:take(3*(2**((packed&7)+1)))

    palette(packed)
    while True:
        count()
        tag=take(1)[0]
        if tag==0x3b:
            if pos!=len(raw) or not frames:raise ValueError("unsupported GIF trailer or missing image")
            return {"loop_count":loop,"image_descriptors":frames,"extension_present":loop is not None}
        if tag==0x2c:
            data=take(9)
            left,top,width,height=struct.unpack_from("<HHHH",data,0)
            if not width or not height:raise ValueError("invalid GIF image rectangle")
            if bounded_canvas and (left+width>w or top+height>h):
                raise ValueError("GIF image rectangle exceeds logical screen")
            palette(data[8])
            if not 2<=take(1)[0]<=8:raise ValueError("unsupported GIF LZW code size")
            subblocks();frames+=1
        elif tag==0x21:
            label=take(1)[0]
            if label!=0xff:
                subblocks();continue
            if take(1)[0]!=11:raise ValueError("unsupported GIF application extension")
            app=take(11)
            if app==b"ANIMEXTS1.0":raise ValueError("alternate looping extension not supported")
            if app!=b"NETSCAPE2.0":
                subblocks();continue
            if header!=b"GIF89a" or frames or loop is not None:
                raise ValueError("late, repeated or unsupported GIF loop declaration")
            if take(1)[0]!=3:raise ValueError("unsupported GIF loop data block")
            data=take(3)
            if data[0]!=1 or take(1)!=b"\x00":
                raise ValueError("unsupported GIF loop data")
            loop=struct.unpack_from("<H",data,1)[0]
        else:raise ValueError("unsupported GIF block separator")


def review(path,expected):
    with path.open("rb") as stream:
        raw=stream.read(MAX_BYTES+1)
    result=inspect(raw)
    return {**result,"expected_loop_count":expected,"matched":result["loop_count"]==expected}


def expected_count(value):
    if value=="absent":return None
    if (not value.isascii() or not value.isdigit() or len(value)>5 or int(value)>65535
            or str(int(value))!=value):
        raise argparse.ArgumentTypeError("expected absent or canonical loop count 0..65535")
    return int(value)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("gif",type=Path)
    p.add_argument("--expected-loop",required=True,type=expected_count)
    args=p.parse_args()
    try:result=review(args.gif,args.expected_loop)
    except (OSError,ValueError,struct.error) as exc:p.exit(2,f"GIF loop review unavailable: {exc}\n")
    print(json.dumps(result));return int(not result["matched"])


if __name__=="__main__":raise SystemExit(main())
