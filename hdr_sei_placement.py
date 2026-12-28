"""Audit selected static HDR10 SEI message placement in standalone HEVC MP4."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess

from hevc_sample_entry_receipt import (config, sample, nal_type, probe, parse_hex_dump,
                                       MAX_FILE, MAX_PACKET, MAX_PACKETS)
from mp4_layout_receipt import review as layout

SELECTED = {137: 24, 144: 4}


def rbsp(nal):
    if nal_type(nal) not in (39,40):
        raise ValueError("SEI NAL required")
    raw=nal[2:]
    out=bytearray()
    zeros=0
    for i,b in enumerate(raw):
        if zeros>=2 and b==3:
            if i+1>=len(raw) or raw[i+1]>3:
                raise ValueError("invalid emulation prevention byte")
            zeros=0
            continue
        if zeros>=2 and b<3:
            raise ValueError("missing emulation prevention byte")
        out.append(b)
        zeros=zeros+1 if b==0 else 0
    return bytes(out)


def sei_types(nal):
    data=rbsp(nal)
    p=0
    found=Counter()
    def extended():
        nonlocal p
        value=0
        while p<len(data):
            b=data[p];p+=1
            value+=b
            if b!=255:
                return value
        raise ValueError("unterminated SEI header")
    while p<len(data):
        if p==len(data)-1 and data[p]==128:
            return found
        kind=extended()
        size=extended()
        if p+size>=len(data):
            raise ValueError("truncated SEI payload or missing trailing bits")
        if kind in SELECTED:
            if size!=SELECTED[kind]:
                raise ValueError("unexpected static HDR message size")
            found[kind]+=1
        p+=size
    raise ValueError("missing SEI trailing bits")


def from_config(data):
    width,_,_=config(data)
    p=23
    counts=Counter()
    for _ in range(data[22]):
        kind=data[p]&63
        n=int.from_bytes(data[p+1:p+3],"big");p+=3
        for _ in range(n):
            size=int.from_bytes(data[p:p+2],"big");p+=2
            nal=data[p:p+size];p+=size
            if kind in (39,40):
                counts.update(sei_types(nal))
    return width,counts


def from_sample(data,width):
    sample(data,width)  # validate complete length-prefixed NAL coverage
    counts=Counter()
    p=0
    while p<len(data):
        size=int.from_bytes(data[p:p+width],"big");p+=width
        nal=data[p:p+size];p+=size
        if nal_type(nal) in (39,40):
            counts.update(sei_types(nal))
    return counts


def placement(config_counts, sample_counts, *, packets, affected):
    return {"config_mastering":config_counts[137],"config_content_light":config_counts[144],
            "sample_mastering":sample_counts[137],"sample_content_light":sample_counts[144],
            "packets":packets,"packets_with_selected_sei":affected,
            "matches":bool(config_counts[137] and config_counts[144] and not affected)}


def review(path,index=0):
    path=Path(path).resolve()
    def stamp(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    before=stamp(path.stat())
    if not 0<before[2]<=MAX_FILE or type(index) is not int or not 0<=index<=64:
        raise ValueError("file/stream budget")
    layout(path)
    s=probe(path,["-show_streams","-show_data","-show_entries",
                  "stream=codec_name,codec_tag_string,extradata,extradata_size"],index)["streams"]
    if len(s)!=1 or s[0]["codec_name"]!="hevc" or s[0]["codec_tag_string"] not in ("hvc1","hev1"):
        raise ValueError("expected selected HEVC MP4 stream")
    s=s[0]
    data=parse_hex_dump(s["extradata"],int(s["extradata_size"]))
    width,configured=from_config(data)
    packets=probe(path,["-show_packets","-show_data_hash","sha256","-show_entries",
                        "packet=pos,size,data_hash"],index)["packets"]
    if not 1<=len(packets)<=MAX_PACKETS:
        raise ValueError("packet budget")
    counts=Counter()
    affected=total=0
    with path.open("rb") as f:
        if stamp(os.fstat(f.fileno()))!=before:
            raise ValueError("input changed")
        for packet in packets:
            pos,size=int(packet["pos"]),int(packet["size"])
            total+=size
            if pos<0 or not 1<=size<=MAX_PACKET or pos+size>before[2] or total>MAX_FILE:
                raise ValueError("sample budget")
            f.seek(pos)
            raw=f.read(size)
            if len(raw)!=size or packet["data_hash"].lower()!="sha256:"+hashlib.sha256(raw).hexdigest():
                raise ValueError("packet data mismatch")
            current=from_sample(raw,width)
            counts.update(current)
            affected+=bool(current)
        if stamp(os.fstat(f.fileno()))!=before or stamp(path.stat())!=before:
            raise ValueError("input changed")
    return {**placement(configured,counts,packets=len(packets),affected=affected),
            "scope":"static_hdr10_sei_message_placement_only",
            "configuration_sha256":hashlib.sha256(data).hexdigest(),"codec_tag":s["codec_tag_string"]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mp4",type=Path);p.add_argument("--video-index",type=int,default=0)
    a=p.parse_args()
    try:r=review(a.mp4,a.video_index)
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
        p.exit(2,"HDR SEI placement evidence unavailable\n")
    print(json.dumps(r,sort_keys=True))
    return int(not r["matches"])


if __name__=="__main__":
    raise SystemExit(main())
