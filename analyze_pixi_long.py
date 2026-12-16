"""Summarize hard upper-gap bounds for the pinned 30 FPS ideal-grid replay."""
from fractions import Fraction as F
from itertools import pairwise
import json
import sys

from analyze_pixi import ordered_trace_digest
from trace import envelope, minimum_long_gaps

def summarize(run):
    frames, stamps = run["frames"], run["rounded_ms"]
    digest = ordered_trace_digest(frames, stamps)
    if (run["synthetic_hz"], run["max_fps"]) != (60, 30):
        raise ValueError("expected the 60 Hz, 30 FPS synthetic study replay")
    if len(frames) != run["callbacks"] or digest != run["ordered_trace_sha256"]:
        raise ValueError("callback trace digest or length mismatch")
    cap = F(100,3)
    gaps = [b-a for a,b in pairwise(stamps)]
    rows = []
    for delta in (F(1,2),F(9),F(17),F(26),F(34)):
        result = minimum_long_gaps(envelope(stamps,delta), cap)
        rows.append(dict(error_ms=str(delta),
                         individually_certain=sum(g-2*delta>cap for g in gaps),
                         minimum_long_gaps=result["minimum_long_gaps"]))
    return dict(callbacks=len(stamps), gaps=len(gaps), max_gap_ms=str(cap),
                rounded_gaps_over_threshold=sum(g>cap for g in gaps),
                ordered_trace_sha256=digest, envelopes=rows)

if __name__ == "__main__":
    print(json.dumps(summarize(json.load(sys.stdin)),indent=2,sort_keys=True))
