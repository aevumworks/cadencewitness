"""Compare exact ordered decoded channels of two trusted 16-bit stereo FLAC files."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess


def run(args):
    return subprocess.run(args, check=True, capture_output=True, timeout=30).stdout


def observe(path):
    path = Path(path).resolve(strict=True)
    if not path.is_file() or path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("expected a small local file")
    streams = json.loads(run(["ffprobe", "-v", "error", "-show_streams",
        "-of", "json", str(path)]))["streams"]
    if len(streams) != 1:
        raise ValueError("expected exactly one FLAC stream")
    stream = streams[0]
    if (stream.get("codec_name"), stream.get("sample_fmt"), stream.get("channel_layout"),
        stream.get("channels"), stream.get("bits_per_raw_sample")) != (
            "flac", "s16", "stereo", 2, "16"):
        raise ValueError("unsupported audio layout or sample format")
    rate = int(stream["sample_rate"])
    count = Fraction(stream["time_base"]) * int(stream["duration_ts"]) * rate
    if not 1 <= rate <= 96000 or count.denominator != 1 or not 0 < count <= 60 * rate:
        raise ValueError("unsupported sample rate or duration")
    raw = run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(path),
               "-map", "0:a:0", "-t", "60.001", "-c:a", "pcm_s16le",
               "-f", "s16le", "pipe:1"])
    count = int(count)
    if len(raw) != 4 * count:
        raise ValueError("decoded count differs from declared count")
    # Each sample contributes exactly two bytes per position.
    left = raw[0::4] + raw[1::4]
    right = raw[2::4] + raw[3::4]
    return rate, count, tuple(hashlib.sha256(b).digest() for b in (left, right))


def compare(reference, candidate):
    rate, count, hashes = observe(reference)
    other_rate, other_count, other = observe(candidate)
    changed = [label for label, a, b in zip(("left", "right"), hashes, other) if a != b]
    same_shape = (rate, count) == (other_rate, other_count)
    return {"matched": same_shape and not changed,
            "sample_rate_match": rate == other_rate,
            "sample_count_match": count == other_count,
            "changed_channels": changed,
            "exact_channel_swap": same_shape and len(changed) == 2 and hashes == other[::-1]}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference")
    p.add_argument("candidate")
    args = p.parse_args(argv)
    try:
        result = compare(args.reference, args.candidate)
    except (OSError, ValueError, KeyError, TypeError, ZeroDivisionError, subprocess.SubprocessError):
        print(json.dumps({"matched": None, "status": "review_unavailable"}))
        return 2
    print(json.dumps(result))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
