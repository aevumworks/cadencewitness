"""Compare explicitly selected video color and pixel-representation declarations, not color fidelity."""
import argparse
import json
from pathlib import Path
import subprocess

FIELDS = ("color_range", "color_space", "color_primaries", "color_transfer", "chroma_location", "pix_fmt")
UNKNOWN = {"", "unknown", "unspecified", "reserved", "n/a"}


def probe(path):
    path = Path(path).resolve()
    if not path.is_file():
        raise ValueError("expected a local video file")
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=" + ",".join(FIELDS), "-of", "json", str(path)],
        capture_output=True, text=True, check=True, timeout=30,
    )
    streams = json.loads(result.stdout).get("streams", [])
    if len(streams) != 1:
        raise ValueError("first video stream unavailable")
    return streams[0]


def compare(before, after, fields):
    if not fields or len(set(fields)) != len(fields) or set(fields) - set(FIELDS):
        raise ValueError("select distinct supported color fields")
    rows = []
    for field in fields:
        a, b = before.get(field), after.get(field)
        if any(not isinstance(x, str) or x.lower() in UNKNOWN for x in (a, b)):
            state = "unknown"
        else:
            state = "match" if a == b else "difference"
        rows.append({"field": field, "reference": a, "delivered": b, "state": state})
    return {"fields": rows, "matches": all(row["state"] == "match" for row in rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("delivered", type=Path)
    parser.add_argument("--field", action="append", choices=FIELDS, required=True)
    args = parser.parse_args()
    try:
        result = compare(probe(args.reference), probe(args.delivered), args.field)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"Cannot check video metadata: {exc}\n")
    print(json.dumps(result, indent=2))
    if any(row["state"] == "difference" for row in result["fields"]):
        return 1
    return 0 if result["matches"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
