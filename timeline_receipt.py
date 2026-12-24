"""Compare decoded frame identities and exact PTS against an approved video."""

import argparse
from fractions import Fraction
import re
from itertools import groupby
import json
from pathlib import Path
import subprocess

from ffprobe_timestamps import integer, probe
from frame_repeats import parse_framehash, report


def read_video(path, ordinal=0):
    points = probe(path, ordinal)
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-protocol_whitelist", "file", "-copyts",
         "-i", str(path.resolve()), "-map", f"0:v:{ordinal}", "-an",
         "-fps_mode", "passthrough", "-enc_time_base", "demux",
         "-f", "framehash", "-hash", "sha256", "-"],
        check=True, capture_output=True, text=True,
    )
    hashed_times, keys = parse_framehash(proc.stdout)
    # Refuse a comparison if the decoded output and source PTS grids disagree.
    report(points, hashed_times, keys)
    return points, keys


def compare(reference, candidate):
    before, keys_before = reference
    after, keys_after = candidate
    if not before or not after or len(before) != len(keys_before) or len(after) != len(keys_after):
        raise ValueError("need nonempty, corresponding PTS and hash sequences")
    same_content = keys_before == keys_after
    result = {
        "reference_frames": len(before), "candidate_frames": len(after),
        "same_decoded_frame_sequence": same_content,
        "same_exact_pts": before == after,
        "matched": same_content and before == after,
        "shifted_frames": None, "offset_runs": None,
    }
    if not same_content:
        # With insertion/deletion/reordering, frame-index shifts need not
        # refer to corresponding images. Never infer alignment from hashes.
        return result
    offsets = [b - a for a, b in zip(before, after)]
    runs, start = [], 0
    for offset, group in groupby(offsets):
        count = sum(1 for _ in group)
        if offset:
            runs.append({"first_frame": start, "last_frame": start + count - 1,
                         "frames": count, "candidate_minus_reference_ms": str(offset)})
        start += count
    result.update(shifted_frames=sum(r["frames"] for r in runs), offset_runs=runs)
    return result



def stream_duration(data):
    """Return the selected video stream's reported duration in exact ms."""
    streams = data.get("streams", [])
    if len(streams) != 1:
        raise ValueError("expected exactly one selected video stream")
    stream = streams[0]
    base = stream.get("time_base")
    if not isinstance(base, str) or not re.fullmatch(r"[0-9]+/[0-9]+", base):
        raise ValueError("missing or invalid video stream time base")
    step = Fraction(base)
    ticks = integer(stream.get("duration_ts"), "video stream duration_ts")
    if step <= 0 or ticks <= 0:
        raise ValueError("nonpositive reported video stream duration")
    return ticks * step * 1000


def read_stream_duration(path, ordinal=0):
    if not path.is_file():
        raise ValueError("expected an existing local media file")
    raw = subprocess.check_output(
        ["ffprobe", "-v", "error", "-protocol_whitelist", "file",
         "-select_streams", f"v:{ordinal}", "-show_entries",
         "stream=time_base,duration_ts", "-of", "json", str(path.resolve())],
        text=True, encoding="utf-8",
    )
    return stream_duration(json.loads(raw))


def require_duration(result, before, after):
    return {**result, "reference_stream_duration_ms": str(before),
            "candidate_stream_duration_ms": str(after),
            "same_reported_stream_duration": before == after,
            "matched": result["matched"] and before == after}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--require-stream-duration", action="store_true",
                        help="also require exact reported video stream duration_ts")
    args = parser.parse_args()
    try:
        result = compare(read_video(args.reference), read_video(args.candidate))
        if args.require_stream_duration:
            result = require_duration(result, read_stream_duration(args.reference),
                                      read_stream_duration(args.candidate))
    except (OSError, ValueError, TypeError, ZeroDivisionError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
