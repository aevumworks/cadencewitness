"""Check one explicitly approved numbered image-sequence inventory before encoding."""
import argparse
import json
import os
from pathlib import Path
import re
import sys

# Deliberately limited to ordinary basename patterns with one integer placeholder.
PATTERN = re.compile(r"([A-Za-z0-9_.-]*)%(?:0([1-9][0-9]?))?d([A-Za-z0-9_.-]+)")
MAX_ENTRIES = 100_000


def inspect(directory, pattern, start, count):
    m = PATTERN.fullmatch(pattern)
    if (not m or len(pattern) > 200 or not isinstance(start, int)
            or not isinstance(count, int) or not 0 <= start <= 10**9
            or not 1 <= count <= MAX_ENTRIES or start+count-1 > 10**9):
        raise ValueError("need one numbered basename pattern and a bounded explicit nonnegative range")
    prefix, width, suffix = m.groups()
    width = int(width or 0)
    if width > 12:
        raise ValueError("padding width exceeds 12")
    # Keep one byte per approved index, not a dict of generated names
    # plus a second dict of observed paths. Preserve exact padding semantics
    # and scan the directory without staging its entire filename inventory.
    states = bytearray(count)
    matching = re.compile(re.escape(prefix) + r"([0-9]+)" + re.escape(suffix))
    unexpected = []
    observed_count = 0
    with os.scandir(directory) as entries:
        for n, entry in enumerate(entries, 1):
            if n > MAX_ENTRIES:
                raise ValueError("directory entry budget exceeded")
            match = matching.fullmatch(entry.name)
            if not match:
                continue
            observed_count += 1
            valid = (not entry.is_symlink() and entry.is_file(follow_symlinks=False)
                     and entry.stat(follow_symlinks=False).st_size > 0)
            digits = match[1]
            index = int(digits)
            if start <= index < start + count and digits == str(index).zfill(width):
                states[index-start] = 1 if valid else 2
            else:
                unexpected.append(entry.name)
    missing = [start+i for i, state in enumerate(states) if state == 0]
    invalid = [start+i for i, state in enumerate(states) if state == 2]
    unexpected.sort()
    return {"matched": not (missing or invalid or unexpected), "expected_count": count,
            "observed_matching_names": observed_count, "missing_indices": missing,
            "nonregular_or_empty_indices": invalid, "unexpected_names": unexpected}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--pattern", required=True)
    p.add_argument("--start", type=int, required=True)
    p.add_argument("--count", type=int, required=True)
    args = p.parse_args(argv)
    try:
        result = inspect(args.directory,args.pattern,args.start,args.count)
    except (ValueError,OSError) as exc:
        print(f"comparison unavailable: {type(exc).__name__}",file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0 if result["matched"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
