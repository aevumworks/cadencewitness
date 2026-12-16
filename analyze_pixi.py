"""Annotate a replay-pixi --trace output without retaining the full trace."""
from fractions import Fraction
from hashlib import sha256
import json
import sys

from trace import classify,envelope

def ordered_trace_digest(frames, rounded_ms):
    """SHA-256 of version line plus ordered ASCII frame,timestamp lines."""
    if len(frames) != len(rounded_ms):
        raise ValueError("inconsistent replay lengths")
    digest = sha256(b"cadencewitness-trace-v1\n")
    for frame, stamp in zip(frames, rounded_ms):
        if type(frame) is not int or type(stamp) is not int:
            raise ValueError("trace pairs must use integer frames and rounded ms")
        digest.update(f"{frame},{stamp}\n".encode("ascii"))
    return digest.hexdigest()


def summarize(run):
    data=dict(run)
    frames=data.pop("frames")
    rounded=data.pop("rounded_ms")
    if len(frames)!=data["callbacks"] or len(rounded)!=len(frames):
        raise ValueError("inconsistent replay lengths")
    digest = ordered_trace_digest(frames, rounded)
    if "ordered_trace_sha256" in data and data["ordered_trace_sha256"] != digest:
        raise ValueError("ordered trace SHA-256 does not match supplied samples")
    data["ordered_trace_sha256"] = digest
    spacing=Fraction(1000,data["max_fps"])
    exact=classify([(Fraction(index*1000,data["synthetic_hz"]),)*2 for index in frames],spacing)
    report=classify(envelope(rounded,".5"),spacing)
    data["exact_ideal_grid_verdict"]=exact["verdict"]
    data["rounded_closed_half_ms_verdict"]=report["verdict"]
    if "certificate" in report:
        data["rounded_certificate"]=report["certificate"]
    return data

if __name__=="__main__":
    print(json.dumps(summarize(json.load(sys.stdin)),sort_keys=True,indent=2,default=str))
