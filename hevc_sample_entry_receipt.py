"""Review a declared hvc1/no-in-band-parameter-sets delivery policy."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess

from mp4_layout_receipt import review as layout

PARAMS={32,33,34}
MAX_FILE=512*1024**2
MAX_PACKET=16*1024**2
MAX_PACKETS=100000


def parse_hex_dump(text,size):
    if type(size) is not int or not 1<=size<=65536 or not isinstance(text,str):
        raise ValueError("bounded HEVC config data required")
    out=bytearray()
    for line in text.splitlines():
        if not line.strip():continue
        address,sep,remainder=line.partition(":")
        if not sep or int(address,16)!=len(out):raise ValueError("invalid hexdump address")
        content=remainder.strip().split("  ",1)[0]
        out.extend(bytes.fromhex(content))
    if len(out)!=size:raise ValueError("invalid hexdump byte count")
    return bytes(out)


def nal_type(nal):
    if len(nal)<2 or nal[0]&128 or not nal[1]&7:raise ValueError("invalid NAL header")
    return (nal[0]>>1)&63


def config(data, *, include_hashes=False):
    if len(data)<23 or data[0]!=1:raise ValueError("expected HEVCDecoderConfigurationRecord")
    width=(data[21]&3)+1
    if width not in (1,2,4):raise ValueError("unsupported NAL length width")
    p=23;counts=Counter();complete={};hashes={}
    for _ in range(data[22]):
        if p+3>len(data):raise ValueError("truncated config array")
        kind=data[p]&63;flag=bool(data[p]&128);count=int.from_bytes(data[p+1:p+3],"big");p+=3
        if kind in complete:raise ValueError("duplicate config NAL array")
        complete[kind]=flag;hashes[kind]=[]
        for _ in range(count):
            if p+2>len(data):raise ValueError("truncated config NAL length")
            length=int.from_bytes(data[p:p+2],"big");p+=2
            if p+length>len(data) or nal_type(data[p:p+length])!=kind:raise ValueError("invalid config NAL")
            counts[kind]+=1;hashes[kind].append(hashlib.sha256(data[p:p+length]).hexdigest());p+=length
    if p!=len(data):raise ValueError("unexpected config tail")
    return (width,counts,complete,hashes) if include_hashes else (width,counts,complete)


def sample(data,width):
    p=0;counts=Counter()
    while p<len(data):
        if p+width>len(data):raise ValueError("truncated sample NAL length")
        n=int.from_bytes(data[p:p+width],"big");p+=width
        if n<2 or p+n>len(data):raise ValueError("invalid sample NAL size")
        counts[nal_type(data[p:p+n])]+=1;p+=n
    if not counts:raise ValueError("empty NAL sample")
    return counts


def probe(path,opts,index):
    result=subprocess.run(["ffprobe","-v","error","-select_streams",f"v:{index}",*opts,
                           "-of","json",str(path)],capture_output=True,timeout=60,check=True)
    if len(result.stdout)>64*1024**2:raise ValueError("probe output budget")
    return json.loads(result.stdout)


def review(path,index=0):
    path=Path(path).resolve()
    if type(index) is not int or not 0<=index<=64 or path.stat().st_size>MAX_FILE:
        raise ValueError("file or stream budget")
    def stamp(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    before=stamp(path.stat())
    layout(path)
    s=probe(path,["-show_streams","-show_data","-show_entries",
              "stream=codec_name,codec_tag_string,extradata,extradata_size"],index)["streams"]
    if len(s)!=1 or s[0]["codec_name"]!="hevc" or s[0]["codec_tag_string"] not in ("hvc1","hev1"):
        raise ValueError("expected one selected HEVC MP4 video stream")
    s=s[0];data=parse_hex_dump(s["extradata"],int(s["extradata_size"]));width,params,flags,hashes=config(data,include_hashes=True)
    packets=probe(path,["-show_packets","-show_data_hash","sha256","-show_entries","packet=pos,size,data_hash"],index)["packets"]
    if not 1<=len(packets)<=MAX_PACKETS:raise ValueError("packet budget")
    counts=Counter();affected=0;total=0
    with path.open("rb") as f:
        if stamp(os.fstat(f.fileno()))!=before:raise ValueError("file changed before read")
        for packet in packets:
            pos=int(packet["pos"]);size=int(packet["size"])
            if pos<0 or not 1<=size<=MAX_PACKET or pos+size>before[2]:raise ValueError("invalid sample range")
            total+=size
            if total>MAX_FILE:raise ValueError("total sample budget")
            f.seek(pos);raw=f.read(size)
            if len(raw)!=size or packet["data_hash"].lower()!="sha256:"+hashlib.sha256(raw).hexdigest():
                raise ValueError("packet bytes do not agree with native probe")
            observed=sample(raw,width)
            count=sum(observed[k] for k in PARAMS)
            affected+=bool(count);counts.update(observed)
        if stamp(os.fstat(f.fileno()))!=before or stamp(path.stat())!=before:raise ValueError("file changed")
    present=all(params[k]>0 for k in PARAMS)
    complete=all(flags.get(k,False) for k in PARAMS)
    return {"matches":s["codec_tag_string"]=="hvc1" and present and complete and affected==0,
            "policy":"hvc1_with_complete_config_parameter_arrays_and_no_inband_vps_sps_pps",
            "video_index":index,"codec_tag":s["codec_tag_string"],"packets":len(packets),
            "length_width":width,"config_parameter_counts":{str(k):params[k] for k in sorted(PARAMS)},
            "config_complete":{str(k):flags.get(k,False) for k in sorted(PARAMS)},
            "config_parameter_sha256":{str(k):hashes.get(k,[]) for k in sorted(PARAMS)},
            "configuration_sha256":hashlib.sha256(data).hexdigest(),
            "inband_parameter_counts":{str(k):counts[k] for k in sorted(PARAMS)},
            "packets_with_inband_parameters":affected,"native_packet_hashes_verified":True}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("mp4",type=Path);p.add_argument("--video-index",type=int,default=0);args=p.parse_args()
    try:r=review(args.mp4,args.video_index)
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):p.exit(2,"HEVC sample review unavailable\n")
    print(json.dumps(r,sort_keys=True))
    return int(not r["matches"])


if __name__=="__main__":raise SystemExit(main())
