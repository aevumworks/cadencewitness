"""Find consecutive identical decoded-frame hashes on an exact video PTS grid.

This is content evidence, not proof of a display freeze or dropped frame.
"""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import re
import subprocess
import tempfile
from itertools import groupby

from ffprobe_timestamps import probe


def _frame_row(line):
    columns = [s.strip() for s in line.split(",")]
    if len(columns) != 6 or columns[0] != "0" or not re.fullmatch(r"[0-9a-f]{64}", columns[-1]):
        raise ValueError("unexpected framehash row")
    return int(columns[2]), (int(columns[4]), columns[-1])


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
        pts, key = _frame_row(line)
        points.append(pts * step)
        keys.append(key)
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


def report_framehash_stream(times, stream):
    """Replay a completed native framehash text stream without storing rows."""
    # Check the same header claims before accepting any records. A second
    # pass over the seekable scratch stream keeps only one current run.
    bases = []
    sha256 = False
    for line in stream:
        sha256 |= "#hash: SHA256" in line
        if line.startswith("#tb 0: "):
            match = re.fullmatch(r"#tb 0: ([0-9]+/[0-9]+)", line.removesuffix("\n"))
            if match:
                bases.append(match[1])
    if len(bases) != 1 or Fraction(bases[0]) <= 0:
        raise ValueError("expected one positive output time base")
    if not sha256:
        raise ValueError("expected SHA256 frame hashes")
    step = 1000 * Fraction(bases[0])
    stream.seek(0)
    runs = []
    start = count = 0
    previous = None

    def close_run(end):
        if end-start > 1:
            runs.append({"first_frame":start,"last_frame":end-1,"frames":end-start,
                         "start_ms":str(times[start]),"end_ms":str(times[end-1]),
                         "pts_span_ms":str(times[end-1]-times[start])})

    for physical in stream:
        for line in physical.splitlines():
            if not line or line.startswith("#"):
                continue
            pts,key = _frame_row(line)
            if count >= len(times):
                raise ValueError("decoded hash grid does not match exact source PTS")
            expected = times[count]
            # Probe returns exact Fractions. Cross multiply on that grid to
            # avoid building a second rational object for every hash row.
            if pts*step.numerator*expected.denominator != expected.numerator*step.denominator:
                raise ValueError("decoded hash grid does not match exact source PTS")
            if key != previous:
                if count-start > 1:
                    close_run(count)
                start = count
                previous = key
            count += 1
    if not count:
        raise ValueError("no decoded frames")
    if count != len(times):
        raise ValueError("decoded hash grid does not match exact source PTS")
    close_run(count)
    return {"frames":count,"equal_adjacent_pairs":sum(r["frames"]-1 for r in runs),
            "identical_decoded_runs":runs}


def inspect(path, ordinal=0):
    times = probe(path, ordinal)
    # FFmpeg output can be large for long deliveries. Use file-backed
    # scratch rather than capturing the entire framehash in memory.
    with tempfile.TemporaryFile(mode="w+t", encoding="utf-8", newline=None) as stream:
        subprocess.run(["ffmpeg", "-v", "error", "-copyts", "-i", str(path.resolve()),
                        "-map", f"0:v:{ordinal}", "-fps_mode", "passthrough",
                        "-enc_time_base", "demux", "-f", "framehash", "-hash", "sha256", "-"],
                       check=True, stdout=stream, stderr=subprocess.PIPE, text=True)
        stream.seek(0)
        return report_framehash_stream(times, stream)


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
