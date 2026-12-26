"""Check top-level movie metadata placement in a trusted ordinary MP4."""
import argparse
import json
import os
from pathlib import Path
import stat
import struct

MAX_BYTES=64*1024**3
MAX_BOXES=10000


def review(path):
    path=Path(path)
    if not path.is_file():raise ValueError("regular file required")
    with path.open("rb") as stream:
        def stamp(st):return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns
        initial=os.fstat(stream.fileno())
        total=initial.st_size
        if not stat.S_ISREG(initial.st_mode) or not 8<=total<=MAX_BYTES:
            raise ValueError("ordinary bounded MP4 required")
        boxes=[];offset=header_bytes=0
        while offset<total:
            if len(boxes)>=MAX_BOXES or total-offset<8:
                raise ValueError("box count or truncated header")
            stream.seek(offset)
            raw=stream.read(8);header_bytes+=len(raw)
            if len(raw)!=8:raise ValueError("truncated header")
            length,kind=struct.unpack(">I4s",raw);header=8
            if length==1:
                ext=stream.read(8);header_bytes+=len(ext)
                if len(ext)!=8:raise ValueError("truncated extended size")
                length=struct.unpack(">Q",ext)[0];header+=8
            elif length==0:
                length=total-offset
            if kind==b"uuid":
                header+=16
            if length<header or length>total-offset:
                raise ValueError("invalid top-level box length")
            if any(x<32 or x>126 for x in kind):
                raise ValueError("unsupported top-level box type")
            boxes.append({"type":kind.decode("ascii"),"offset":offset,"size":length})
            offset+=length
        if stamp(initial)!=stamp(os.fstat(stream.fileno())):
            raise ValueError("file changed during review")
    kinds=[x["type"] for x in boxes]
    if ("moof" in kinds or "mfra" in kinds or kinds.count("ftyp")!=1
            or kinds[0]!="ftyp" or kinds.count("moov")!=1 or not kinds.count("mdat")):
        raise ValueError("expected ordinary nonfragmented top-level MP4 layout")
    movie=next(x for x in boxes if x["type"]=="moov")
    first_data=next(x for x in boxes if x["type"]=="mdat")
    before=movie["offset"]+movie["size"]<=first_data["offset"]
    return {"scope":"ordinary_mp4_top_level_moov_before_first_mdat",
            "moov_before_mdat":before,"file_bytes":total,"movie_offset":movie["offset"],
            "movie_end":movie["offset"]+movie["size"],"first_mdat_offset":first_data["offset"],
            "box_header_bytes_read":header_bytes,"boxes":boxes}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("mp4",type=Path);a=p.parse_args()
    try:result=review(a.mp4)
    except (OSError,ValueError,struct.error):
        p.exit(2,"MP4 layout review unavailable\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["moov_before_mdat"])


if __name__=="__main__":raise SystemExit(main())
