"""Check selected stream-copy concat prerequisites for single-stream video files."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess


FIELDS = ("codec_name", "width", "height", "pix_fmt", "time_base")


def signature(data):
    streams = data.get("streams", [])
    if len(streams) != 1 or streams[0].get("codec_type") != "video":
        raise ValueError("expected a single video stream with no other streams")
    stream = streams[0]
    result = {k: stream.get(k) for k in FIELDS}
    if any(v is None or v == "" or v == "unknown" for v in result.values()):
        raise ValueError("missing stream properties")
    base = Fraction(result["time_base"])
    if base <= 0:
        raise ValueError("invalid time base")
    result["time_base"] = str(base)
    return result


def inspect(path):
    if not path.is_file():
        raise ValueError("expected an existing local media file")
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-show_entries",
         "stream=codec_type,codec_name,width,height,pix_fmt,time_base",
         "-of", "json", str(path.resolve())], text=True)
    return signature(json.loads(out))


def compare(items):
    if len(items) < 2:
        raise ValueError("expected at least two inputs")
    baseline = items[0]
    return [{"input_index": i, "field": key, "reference": baseline[key], "actual": row[key]}
            for i,row in enumerate(items[1:], 1) for key in FIELDS
            if row[key] != baseline[key]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    try:
        result = [inspect(path) for path in args.files]
        mismatches = compare(result)
    except (OSError, ValueError, TypeError, ZeroDivisionError, subprocess.CalledProcessError) as e:
        parser.error(str(e))
    print(json.dumps({"checked_stream_fields": FIELDS,
                      "input_signatures": result, "mismatches": mismatches}, indent=2))
    return int(bool(mismatches))


if __name__ == "__main__":
    raise SystemExit(main())
