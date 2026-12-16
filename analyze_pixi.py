"""Annotate a replay-pixi --trace output without retaining the full trace."""
from fractions import Fraction
import json
import sys

from trace import classify,envelope

def summarize(run):
    data=dict(run)
    frames=data.pop("frames")
    rounded=data.pop("rounded_ms")
    if len(frames)!=data["callbacks"] or len(rounded)!=len(frames):
        raise ValueError("inconsistent replay lengths")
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
