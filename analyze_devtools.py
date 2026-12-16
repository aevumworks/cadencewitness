"""Reproduce the late-gap analysis on one hash-pinned public DevTools trace."""
import argparse
from fractions import Fraction
import gzip
from hashlib import sha256
from itertools import pairwise
import json
from pathlib import Path

from trace import minimum_long_gaps

COMMIT = "f0b2c5af69ddbf766b95bef15bcce6feeb934352"
TRACE_URL = (
    f"https://raw.githubusercontent.com/ChromeDevTools/devtools-frontend/{COMMIT}/"
    "front_end/panels/timeline/fixtures/traces/threejs-gpu.json.gz"
)
TRACE_SHA = "db4c3ab656e7f2360cb6a3a5b2cd9315b0f70d1f7ae1819c1ea9c1f45d399922"
OFFSET_SHA = "1c5f62a362ffca647a95b14866f80603fe8b40598568043088d65aa8d8c3b703"
CLOTH_URL = "https://threejs.org/examples/webgl_animation_cloth.html"
FRAME = "E716C25FA0A0606CFAB341C907E84C6B"


def offsets_digest(offsets):
    return sha256("".join(f"{v}\n" for v in offsets).encode("ascii")).hexdigest()


def read_offsets(blob):
    if sha256(blob).hexdigest() != TRACE_SHA:
        raise ValueError("compressed trace SHA-256 mismatch")
    events = json.loads(gzip.decompress(blob))
    streams = {}
    for name in ("FireAnimationFrame", "FunctionCall", "RequestAnimationFrame"):
        streams[name] = sorted((e for e in events
            if (e["name"], e.get("pid"), e.get("tid")) == (name, 3601132, 1)),
            key=lambda e: e["ts"])
    fires, calls, requests = streams.values()
    if not len(fires) == len(calls) == len(requests) == 63:
        raise ValueError("unexpected event counts")
    for i, (fire, call, request) in enumerate(zip(fires, calls, requests)):
        f, c, r = (e["args"]["data"] for e in (fire, call, request))
        callsite = r["stackTrace"][0]
        if (
            (fire["ph"], call["ph"], request["ph"]) != ("X", "X", "I")
            or any(d["frame"] != FRAME for d in (f, c, r))
            or (f["id"], r["id"]) != (262+i, 263+i)
            or (c["url"], c["functionName"], c["lineNumber"]) != (CLOTH_URL, "animate", 610)
            or (callsite["url"], callsite["functionName"], callsite["lineNumber"]) != (CLOTH_URL, "animate", 612)
            or not fire["ts"] <= call["ts"] <= request["ts"] <= call["ts"]+call["dur"] <= fire["ts"]+fire["dur"]
            or (i+1 < len(fires) and fire["ts"]+fire["dur"] > fires[i+1]["ts"])
        ):
            raise ValueError(f"request/call/fire linkage differs at event {i}")
    offsets = [e["ts"]-calls[0]["ts"] for e in calls]
    if offsets_digest(offsets) != OFFSET_SHA:
        raise ValueError("ordered callback offsets SHA-256 mismatch")
    return offsets


def attainable_counts(windows, threshold):
    """Exact integer count spectrum for strictly separated ordered windows."""
    if type(threshold) is not int or threshold < 0:
        raise ValueError("threshold must be a nonnegative integer")
    if not windows:
        return [0]
    if any(type(lo) is not int or type(hi) is not int or lo > hi for lo, hi in windows) or any(a[1] >= b[0] for a, b in pairwise(windows)):
        raise ValueError("count spectrum requires nonempty, strictly separated integer windows")
    states = {0: windows[0]}
    for lo, hi in windows[1:]:
        nxt = {}

        def add(k, lower, upper):
            if lower <= upper:
                a, b = nxt.get(k, (lower, upper))
                nxt[k] = (min(a, lower), max(b, upper))

        for k, (a, b) in states.items():
            # Existence of a short-enough predecessor depends only on the
            # latest reachable b; existence of a late edge on the earliest a.
            add(k, lo, min(hi, b+threshold))
            add(k+1, max(lo, a+threshold+1), hi)
        states = nxt
    return sorted(states)


def phase_sweep(offsets, cap):
    histogram = {}
    for phase in range(1000):
        printed = [(v+phase+500)//1000*1000-phase for v in offsets]
        windows = [(0,0)]+[(v-500,v+499) for v in printed[1:]]
        pairwise_only = sum(b[0]-a[1]>cap for a,b in pairwise(windows))
        global_count = minimum_long_gaps(windows,cap)["minimum_long_gaps"]
        key = global_count-pairwise_only
        histogram[key] = histogram.get(key,0)+1
    return histogram


def summarize(offsets):
    rounded = [(v+500)//1000*1000 for v in offsets]
    half_up = [(0, 0)]+[(v-500,v+499) for v in rounded[1:]]
    closed = [(0, 0)]+[(v-500,v+500) for v in rounded[1:]]
    rows = []
    for cap in (50000, 50050):
        forced = sum(b[0]-a[1]>cap for a,b in pairwise(half_up))
        exact = minimum_long_gaps(half_up, cap)
        spectrum = attainable_counts(half_up, cap)
        if exact["minimum_long_gaps"] != spectrum[0]:
            raise AssertionError("independent exact algorithms disagree")
        rows.append({
            "example_threshold_us": cap,
            "raw_marker_gaps_over_threshold": sum(b-a>cap for a,b in pairwise(offsets)),
            "rounded_gaps_over_threshold": sum(b-a>cap for a,b in pairwise(rounded)),
            "individually_certain_half_up": forced,
            "exact_minimum_half_up": spectrum[0],
            "exact_minimum_symmetric_closed": minimum_long_gaps(closed,cap)["minimum_long_gaps"],
            "attainable_counts_half_up": spectrum,
            "certificates_not_detectable_pairwise": [
                {**c, "printed_ms": [v//1000 for v in rounded[c["start_index"]:c["end_index"]+1]]}
                for c in exact["certificates"]
                if c["end_index"]-c["start_index"]>1
                and all(b[0]-a[1]<=cap for a,b in pairwise(
                    half_up[c["start_index"]:c["end_index"]+1]))
            ]
        })
    return {"callback_markers":len(offsets), "source_commit":COMMIT,
            "compressed_trace_sha256":TRACE_SHA,"offsets_sha256":offsets_digest(offsets),
            "first_offset_fixed_us":0,"examples":rows,
            "half_up_phase_sweep_50050us":phase_sweep(offsets,50050)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog=f"Pinned source: {TRACE_URL}")
    parser.add_argument("trace_gzip",type=Path, help="original pinned .json.gz bytes")
    args = parser.parse_args()
    try:
        out = summarize(read_offsets(args.trace_gzip.read_bytes()))
    except (OSError,ValueError,KeyError) as e:
        parser.error(str(e))
    print(json.dumps(out, sort_keys=True, indent=2,
                     default=lambda x: int(x) if isinstance(x,Fraction) and x.denominator==1 else str(x)))


if __name__ == "__main__":
    main()
