"""Compare an expected chapter inventory, exact times, and title strings."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import re
import subprocess


def inventory(data):
    if not isinstance(data, dict) or not isinstance(data.get("chapters"), list):
        raise ValueError("chapter inventory unavailable")
    rows = []
    for chapter in data["chapters"]:
        if not isinstance(chapter, dict):
            raise ValueError("invalid chapter")
        base = chapter.get("time_base")
        start, end = chapter.get("start"), chapter.get("end")
        if (not isinstance(base, str) or not re.fullmatch(r"[0-9]+/[0-9]+", base)
                or type(start) is not int or type(end) is not int):
            raise ValueError("chapter needs integer ticks and a rational timebase")
        try:
            scale = Fraction(base)
        except (ValueError, ZeroDivisionError) as exc:
            raise ValueError("invalid chapter timebase") from exc
        if scale <= 0 or end < start:
            raise ValueError("invalid chapter interval")
        tags = chapter.get("tags", {})
        if not isinstance(tags, dict) or ("title" in tags and not isinstance(tags["title"], str)):
            raise ValueError("invalid chapter title")
        rows.append({"start": str(start * scale), "end": str(end * scale),
                     "title": tags.get("title")})
    return rows


def probe(path):
    path = Path(path).resolve()
    if not path.is_file():
        raise ValueError("expected a local media file")
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_chapters", "-of", "json", str(path)],
        capture_output=True, encoding="utf-8", check=True, timeout=30)
    return inventory(json.loads(result.stdout))


def compare(reference, delivered):
    if not reference:
        raise ValueError("reference must contain at least one expected chapter")
    differences = []
    for i in range(max(len(reference), len(delivered))):
        a = reference[i] if i < len(reference) else None
        b = delivered[i] if i < len(delivered) else None
        if a == b:
            continue
        fields = (["missing"] if b is None else ["extra"] if a is None else
                  [field for field in ("start", "end", "title") if a[field] != b[field]])
        differences.append({"position": i + 1, "fields": fields,
                            "reference": a, "delivered": b})
    return {"matches": not differences, "reference_count": len(reference),
            "delivered_count": len(delivered), "differences": differences}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("delivered", type=Path)
    args = parser.parse_args()
    try:
        result = compare(probe(args.reference), probe(args.delivered))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"Cannot check chapters: {exc}\n")
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return int(not result["matches"])


if __name__ == "__main__":
    raise SystemExit(main())
