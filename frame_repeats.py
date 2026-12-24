"""Find consecutive identical decoded-frame hashes on an exact video PTS grid.

This is content evidence, not proof of a display freeze or dropped frame.
"""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import re
import subprocess
from itertools import groupby

from ffprobe_timestamps import probe


def parse_framehash(text):
    bases = re.findall(r"^#tb 0: ([0-9]+/[0-9]+)$", text, re.M)
    if len(bases) != 1 or Fraction(bases[0]) <= 0:
        raise ValueError("expected one positive output time base")
    step = 1000 * Fraction(bases[0])
    if "#hash: SHA256" not in text:
        raise ValueError("expected SHA256 frame hashes")
    points, keys = [], []
    for line in text.splitlines():
        if not line or line.startswith("#"):
            continue
        columns = [s.strip() for s in line.split(",")]
        if len(columns) != 6 or columns[0] != "0" or not re.fullmatch(r"[0-9a-f]{64}", columns[-1]):
            raise ValueError("unexpected framehash row")
        points.append(int(columns[2]) * step)
        keys.append((int(columns[4]), columns[-1]))
    if not points:
        raise ValueError("no decoded frames")
    return points, keys


def report(times, hashed_times, keys):
    if times != hashed_times or len(times) != len(keys):
        raise ValueError("decoded hash grid does not match exact source PTS")
    runs, start = [], 0
    for _, group in groupby(keys):
        count = sum(1 for _ in group)
        if count > 1:
            end = start + count - 1
            runs.append({"first_frame": start, "last_frame": end, "frames": count,
                         "start_ms": str(times[start]), "end_ms": str(times[end]),
                         "pts_span_ms": str(times[end] - times[start])})
        start += count
    return {"frames": len(times), "equal_adjacent_pairs": sum(r["frames"] - 1 for r in runs),
            "identical_decoded_runs": runs}


def inspect(path, ordinal=0):
    times = probe(path, ordinal)
    proc = subprocess.run(["ffmpeg", "-v", "error", "-copyts", "-i", str(path.resolve()),
                           "-map", f"0:v:{ordinal}", "-fps_mode", "passthrough",
                           "-enc_time_base", "demux", "-f", "framehash", "-hash", "sha256", "-"],
                          check=True, capture_output=True, text=True)
    return report(times, *parse_framehash(proc.stdout))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--video-stream", type=int, default=0)
    args = parser.parse_args()
    try:
        result = inspect(args.video, args.video_stream)
    except (ValueError, OSError, subprocess.CalledProcessError, ZeroDivisionError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))
