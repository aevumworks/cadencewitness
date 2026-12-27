"""Capture and compare independently pinned exact HEVC VPS/SPS/PPS bytes."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from hevc_sample_entry_receipt import review, MAX_FILE

SCHEMA="cadencewitness.hevc-parameter-arrays.v1"
HEX=set("0123456789abcdef")


def valid_hex(value):
    return isinstance(value,str) and len(value)==64 and all(c in HEX for c in value)


def sha_file(path):
    digest=hashlib.sha256();total=0
    with Path(path).open("rb") as f:
        while chunk:=f.read(1024*1024):
            total+=len(chunk)
            if total>MAX_FILE:raise ValueError("source byte budget")
            digest.update(chunk)
    return digest.hexdigest()


def projection(report):
    return {"length_width":report["length_width"],"config_parameter_sha256":report["config_parameter_sha256"]}


def capture(source,source_pin,index,out):
    if not valid_hex(source_pin) or sha_file(source)!=source_pin:
        raise ValueError("approved source hash mismatch")
    observed=review(source,index)
    if not observed["matches"] or sha_file(source)!=source_pin:
        raise ValueError("approved source policy not met or bytes changed")
    contract={"schema":SCHEMA,"source_sha256":source_pin,"video_index":index,**projection(observed)}
    raw=(json.dumps(contract,sort_keys=True,separators=(",",":"))+"\n").encode()
    if len(raw)>65536 or any(len(v)>1024 for v in contract["config_parameter_sha256"].values()):
        raise ValueError("contract byte or parameter budget")
    with Path(out).open("xb") as f:f.write(raw)
    return {"contract_sha256":hashlib.sha256(raw).hexdigest(),"source_sha256":source_pin}


def read_contract(path,pin):
    with Path(path).open("rb") as f:raw=f.read(65537)
    if not raw or len(raw)>65536 or not valid_hex(pin) or hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError("contract pin mismatch or byte budget")
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError("duplicate member")
            out[k]=v
        return out
    c=json.loads(raw.decode("utf8"),object_pairs_hook=unique)
    if (not isinstance(c,dict) or set(c)!={"schema","source_sha256","video_index","length_width","config_parameter_sha256"}
        or c["schema"]!=SCHEMA or not valid_hex(c["source_sha256"]) or type(c["video_index"]) is not int
        or not 0<=c["video_index"]<=64 or type(c["length_width"]) is not int or c["length_width"] not in (1,2,4)):
        raise ValueError("invalid HEVC contract")
    params=c["config_parameter_sha256"]
    if (not isinstance(params,dict) or set(params)!={"32","33","34"} or
        any(not isinstance(v,list) or not 1<=len(v)<=1024 or not all(valid_hex(x) for x in v) for v in params.values())):
        raise ValueError("invalid parameter array roster")
    return c


def verify(contract,pin,candidate):
    c=read_contract(contract,pin);r=review(candidate,c["video_index"])
    expected=c["config_parameter_sha256"];actual=r["config_parameter_sha256"]
    changed=[kind for kind in ("32","33","34") if expected[kind]!=actual[kind]]
    width_match=c["length_width"]==r["length_width"]
    return {"matches":r["matches"] and width_match and not changed,
            "placement_policy_matches":r["matches"],"nal_length_width_matches":width_match,
            "changed_parameter_types":changed,"approved_config_parameter_sha256":expected,
            "candidate_config_parameter_sha256":actual,"original_source_sha256":c["source_sha256"],
            "contract_sha256":pin}


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="command",required=True)
    c=sub.add_parser("capture");c.add_argument("source",type=Path);c.add_argument("--require-source-sha256",required=True);c.add_argument("--video-index",type=int,default=0);c.add_argument("--out",type=Path,required=True)
    v=sub.add_parser("verify");v.add_argument("contract",type=Path);v.add_argument("candidate",type=Path);v.add_argument("--require-contract-sha256",required=True)
    a=p.parse_args()
    try:
        if a.command=="capture":
            r=capture(a.source,a.require_source_sha256,a.video_index,a.out);code=0
        else:
            r=verify(a.contract,a.require_contract_sha256,a.candidate);code=int(not r["matches"])
    except (OSError,ValueError,KeyError,TypeError,RecursionError,subprocess.SubprocessError):
        p.exit(2,"HEVC parameter contract unavailable\n")
    print(json.dumps(r,sort_keys=True));return code


if __name__=="__main__":raise SystemExit(main())
