"""Extract exact rational millisecond frame PTS from one local video stream."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import re
import subprocess
import sys


def integer(value, label):
    if type(value) is int:
        return value
    if isinstance(value, str) and re.fullmatch(r"-?[0-9]+", value):
        return int(value)
    raise ValueError(f"missing or noninteger {label}")


def timestamps(data):
    streams = data.get("streams", [])
    if len(streams) != 1:
        raise ValueError("expected exactly one selected video stream")
    stream = streams[0]
    index = integer(stream.get("index"), "stream index")
    base = stream.get("time_base")
    if not isinstance(base, str) or not re.fullmatch(r"[0-9]+/[0-9]+", base):
        raise ValueError("missing or invalid stream time base")
    step = 1000 * Fraction(base)
    if step <= 0:
        raise ValueError("nonpositive stream time base")
    # The scale is positive, so raw integer PTS has exactly the same ordering.
    # Compute the millisecond scale once instead of reducing two Fractions
    # per frame and comparing rational timestamps.
    times = []
    previous_pts = None
    for n, frame in enumerate(data.get("frames", [])):
        if integer(frame.get("stream_index"), "frame stream index") != index:
            raise ValueError("frame from a different stream")
        pts = integer(frame.get("pts"), f"PTS at frame {n}")
        if previous_pts is not None and pts < previous_pts:
            raise ValueError(f"decreasing PTS at frame {n}; no reordering performed")
        times.append(pts * step)
        previous_pts = pts
    if not times:
        raise ValueError("no frames with PTS")
    return times


def probe(path, video_stream=0):
    if not path.is_file():
        raise ValueError("expected an existing local video file")
    if video_stream < 0:
        raise ValueError("video stream ordinal must be nonnegative")
    command = ["ffprobe", "-v", "error", "-select_streams", f"v:{video_stream}",
               "-show_frames", "-show_entries", "stream=index,time_base:frame=stream_index,pts",
               "-of", "json", str(path.resolve())]
    result = subprocess.run(command, check=True, capture_output=True, text=True, encoding="utf-8")
    return timestamps(json.loads(result.stdout))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("video", type=Path)
    p.add_argument("--video-stream", type=int, default=0,
                   help="zero-based video-stream ordinal (default: 0)")
    args = p.parse_args(argv)
    try:
        values = probe(args.video, args.video_stream)
    except (OSError, subprocess.CalledProcessError, ValueError, TypeError, ZeroDivisionError, AttributeError) as exc:
        p.error(str(exc))
    print("\n".join(map(str, values)))


if __name__ == "__main__":
    sys.exit(main())
