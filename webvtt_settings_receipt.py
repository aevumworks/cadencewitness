"""Compare one standalone WebVTT subtitle sequence and observed per-cue side data."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from subtitle_receipt import parse as packet_parse

TYPES=("WebVTT ID","WebVTT Settings")


def parse(data):
    packets=packet_parse(data,expected_codec="webvtt")
    result=[]
    for packet,ordinary in zip(data["packets"],packets):
        entries=packet.get("side_data_list",[])
        if not isinstance(entries,list):
            raise ValueError("unsupported packet side data")
        metadata={}
        for item in entries:
            typ=item.get("side_data_type")
            digest=item.get("data_hash")
            if (typ not in TYPES or typ in metadata or not isinstance(digest,str)
                    or not re.fullmatch(r"SHA256:[a-fA-F0-9]{64}",digest)):
                raise ValueError("ambiguous or unavailable cue side-data digest")
            metadata[typ]=digest.lower()
        result.append((ordinary,metadata.get(TYPES[0]),metadata.get(TYPES[1])))
    return result


def read(path):
    if not path.is_file() or path.stat().st_size>16*1024*1024:
        raise ValueError("expected bounded trusted standalone WebVTT file")
    raw=subprocess.check_output(
        ["ffprobe","-v","error","-protocol_whitelist","file","-f","webvtt",
         "-select_streams","s:0","-show_packets","-show_data_hash","sha256",
         "-show_entries","stream=codec_name,time_base:packet=pts,duration,size,data_hash:packet_side_data=side_data_type,data_hash",
         "-of","json",str(path.resolve())],
        text=True,encoding="utf-8",timeout=30)
    return parse(json.loads(raw))


def compare(before,after):
    if not any(row[2] is not None for row in before):
        raise ValueError("reference cue settings evidence unavailable")
    timing=[r[0][:2] for r in before]==[r[0][:2] for r in after]
    payload=[r[0][2:] for r in before]==[r[0][2:] for r in after]
    ids=[r[1] for r in before]==[r[1] for r in after]
    settings=[r[2] for r in before]==[r[2] for r in after]
    return {"reference_cues":len(before),"delivered_cues":len(after),
            "same_exact_timing":timing,"same_payload_sequence":payload,
            "same_observed_cue_ids":ids,"same_observed_cue_settings":settings,
            "changed_id_indices":[i for i,(a,b) in enumerate(zip(before,after)) if a[1]!=b[1]]
            if timing and payload else None,
            "changed_settings_indices":[i for i,(a,b) in enumerate(zip(before,after)) if a[2]!=b[2]]
            if timing and payload else None,
            "matched":timing and payload and ids and settings}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference",type=Path);p.add_argument("candidate",type=Path)
    a=p.parse_args()
    try:r=compare(read(a.reference),read(a.candidate))
    except (OSError,ValueError,TypeError,AttributeError,ZeroDivisionError,
            subprocess.CalledProcessError,subprocess.TimeoutExpired):
        p.exit(2,"unable to review WebVTT cue evidence\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])


if __name__=="__main__":raise SystemExit(main())
