"""Compare one selected SubRip packet sequence, exact starts and durations."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import re
import subprocess

from ffprobe_timestamps import integer


def parse(data, *, expected_codec="subrip"):
    streams = data.get("streams", [])
    if len(streams) != 1 or streams[0].get("codec_name") != expected_codec:
        raise ValueError("expected one selected subtitle stream of the declared codec")
    base = streams[0].get("time_base")
    if not isinstance(base, str) or not re.fullmatch(r"[0-9]+/[0-9]+", base):
        raise ValueError("invalid subtitle time base")
    unit = Fraction(base) * 1000
    if unit <= 0:
        raise ValueError("nonpositive subtitle time base")
    packets = data.get("packets", [])
    if not isinstance(packets, list) or not 1 <= len(packets) <= 10000:
        raise ValueError("expected 1 to 10000 subtitle packets")
    result = []
    for p in packets:
        pts = integer(p.get("pts"), "subtitle PTS") * unit
        duration = integer(p.get("duration"), "subtitle duration") * unit
        size = integer(p.get("size"), "subtitle size")
        digest = p.get("data_hash")
        if duration <= 0 or size <= 0 or not isinstance(digest, str) or not re.fullmatch(
                r"SHA256:[a-fA-F0-9]{64}", digest):
            raise ValueError("invalid subtitle packet duration, size or digest")
        result.append((pts, duration, size, digest.lower()))
    return result


def read_subtitles(path, ordinal=0):
    if not path.is_file() or ordinal < 0:
        raise ValueError("expected existing file and nonnegative stream ordinal")
    raw = subprocess.check_output(
        ["ffprobe", "-v", "error", "-protocol_whitelist", "file",
         "-select_streams", f"s:{ordinal}", "-show_packets", "-show_data_hash", "sha256",
         "-show_entries", "stream=codec_name,time_base:packet=pts,duration,size,data_hash",
         "-of", "json", str(path.resolve())], text=True, encoding="utf-8")
    return parse(json.loads(raw))


def compare(before, after):
    same_payload = [p[2:] for p in before] == [p[2:] for p in after]
    same_timing = [p[:2] for p in before] == [p[:2] for p in after]
    return {"reference_packets": len(before), "candidate_packets": len(after),
            "same_payload_sequence": same_payload, "same_exact_timing": same_timing,
            "matched": same_payload and same_timing,
            "changed_timing_positions": [
                {"packet": i, "start_offset_ms": str(b[0] - a[0]),
                 "duration_offset_ms": str(b[1] - a[1])}
                for i, (a, b) in enumerate(zip(before, after)) if a[:2] != b[:2]
            ] if same_payload else None}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference", type=Path)
    p.add_argument("candidate", type=Path)
    p.add_argument("--subtitle-stream", type=int, default=0, help="zero-based candidate subtitle ordinal (also reference unless overridden)")
    p.add_argument("--reference-subtitle-stream", type=int, help="override the reference subtitle ordinal")
    a = p.parse_args()
    try:
        ref_ordinal = a.subtitle_stream if a.reference_subtitle_stream is None else a.reference_subtitle_stream
        result = compare(read_subtitles(a.reference, ref_ordinal),
                         read_subtitles(a.candidate, a.subtitle_stream))
    except (OSError, ValueError, ZeroDivisionError, TypeError, AttributeError, subprocess.CalledProcessError):
        p.error("unable to read selected SubRip packet sequence")
    print(json.dumps(result, indent=2))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
