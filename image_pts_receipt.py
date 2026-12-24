"""Compare image2 packet-PTS filenames against one explicit mux trace."""
import argparse
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import re
import sys

PATTERN = re.compile(r"frame_(-?(?:0|[1-9][0-9]*))\.png")
TRACE = re.compile(r"(-?(?:0|[1-9][0-9]*)) ([1-9][0-9]*/[1-9][0-9]*)")


def expected(trace):
    counter = Counter()
    base = None
    for count, line in enumerate(trace.split("\n"), 1):
        if line.endswith("\r"):
            line = line[:-1]
        m = TRACE.fullmatch(line)
        if not m or len(m[1]) > 20 or len(m[2]) > 41:
            raise ValueError("expected one canonical integer PTS and positive time base per line")
        index = int(m[1])
        if str(index) != m[1]:
            raise ValueError("noncanonical packet PTS")
        tb = Fraction(m[2])
        if base is None:
            base = tb
        elif base != tb:
            raise ValueError("mixed time bases")
        counter[index] += 1
        if count > 100_000:
            raise ValueError("packet budget exceeded")
    if not counter:
        raise ValueError("no packet records")
    return counter, base


def compare(trace, observed):
    counter, base = expected(trace[:-1] if trace.endswith("\n") else trace)
    names = {f"frame_{index}.png" for index in counter}
    unexpected = sorted(set(observed) - names)
    missing = sorted(names - set(observed))
    invalid = sorted(n for n in names & set(observed) if not observed[n])
    repeated = [{"pts": k, "packet_count": v} for k, v in sorted(counter.items()) if v > 1]
    return {"matched": not (unexpected or missing or invalid or repeated),
            "packet_count": sum(counter.values()), "unique_expected_names": len(names),
            "time_base": str(base), "repeated_packet_pts": repeated,
            "missing": missing, "nonregular_or_empty": invalid, "unexpected": unexpected}


def inspect(trace_path, directory):
    with trace_path.open("rb") as f:
        raw = f.read(2_097_153)
    if len(raw) > 2_097_152:
        raise ValueError("trace exceeds byte budget")
    observed = {}
    for n, path in enumerate(directory.iterdir(), start=1):
        if n > 100_000:
            raise ValueError("directory entry budget exceeded")
        m = PATTERN.fullmatch(path.name)
        if m:
            observed[path.name] = (not path.is_symlink() and path.is_file()
                                   and path.stat().st_size > 0)
    return compare(raw.decode("utf-8"), observed)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args(argv)
    try:
        report = inspect(args.trace, args.directory)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"comparison unavailable: {type(exc).__name__}", file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0 if report["matched"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
