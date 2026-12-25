"""Compare one approved ASS subtitle header, packet sequence and exact timing."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from subtitle_receipt import compare as compare_packets, parse as parse_packets


def parse(data):
    packets = parse_packets(data, expected_codec="ass")
    header = data["streams"][0].get("extradata_hash")
    if not isinstance(header, str) or not re.fullmatch(r"SHA256:[a-fA-F0-9]{64}", header):
        raise ValueError("missing or invalid ASS header digest")
    return header.lower(), packets


def read(path, ordinal):
    if not path.is_file() or path.stat().st_size > 128 * 1024 * 1024 or ordinal < 0:
        raise ValueError("expected a small trusted file and nonnegative subtitle ordinal")
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file",
        "-select_streams", f"s:{ordinal}", "-show_streams", "-show_packets",
        "-show_data_hash", "sha256", "-show_entries",
        "stream=codec_name,time_base,extradata_hash:packet=pts,duration,size,data_hash",
        "-of", "json", str(path.resolve())], timeout=30)
    return parse(json.loads(raw))


def compare(reference, candidate):
    before_header, before_packets = reference
    after_header, after_packets = candidate
    out = compare_packets(before_packets, after_packets)
    out["same_header_bytes"] = before_header == after_header
    out["matched"] = out["matched"] and out["same_header_bytes"]
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference", type=Path)
    p.add_argument("candidate", type=Path)
    p.add_argument("--reference-subtitle-stream", type=int, default=0)
    p.add_argument("--subtitle-stream", type=int, default=0)
    args = p.parse_args()
    try:
        out = compare(read(args.reference, args.reference_subtitle_stream),
                      read(args.candidate, args.subtitle_stream))
    except (OSError, ValueError, TypeError, AttributeError, KeyError,
            ZeroDivisionError, subprocess.SubprocessError):
        p.error("unable to compare ASS subtitle header and packets")
    print(json.dumps(out, indent=2))
    return int(not out["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
