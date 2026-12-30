"""Compare independently paired picture/audio anchor times with exact rational arithmetic."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import re


def rational(value):
    if type(value) not in (int, str):
        raise ValueError("time must be an integer or exact string")
    text = str(value)
    if len(text) > 64 or not re.fullmatch(r"-?[0-9]+(?:\.[0-9]+|/[0-9]+)?", text):
        raise ValueError("invalid exact time")
    return Fraction(text)


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON member")
        result[key] = value
    return result


def no_constant(_):
    raise ValueError("nonfinite JSON")


def load(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(1048577)
    if len(raw) > 1048576:
        raise ValueError("input too large")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=no_constant)


def index(rows, *, allow_empty=False):
    if not isinstance(rows, list) or not (0 if allow_empty else 1) <= len(rows) <= 10000:
        raise ValueError("invalid count of independently paired anchors")
    result = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"id", "picture_ms", "audio_ms"}:
            raise ValueError("unexpected anchor fields")
        key = row["id"]
        if not isinstance(key, str) or not key.strip() or len(key) > 128 or key in result:
            raise ValueError("ambiguous or invalid anchor ID")
        result[key] = (rational(row["picture_ms"]), rational(row["audio_ms"]))
    return result


def compare(reference, candidate, *, mode, tolerance):
    if mode not in ("relative", "absolute", "both"):
        raise ValueError("unknown comparison mode")
    tolerance = rational(tolerance)
    if tolerance < 0:
        raise ValueError("negative tolerance")
    before, after = index(reference), index(candidate, allow_empty=True)
    issues = []
    for key in sorted(before.keys() | after.keys()):
        if key not in after:
            issues.append({"id": key, "status": "missing"})
            continue
        if key not in before:
            issues.append({"id": key, "status": "extra"})
            continue
        p, a = before[key]
        q, b = after[key]
        errors = {}
        # Compare unreduced integer differences against the exact threshold.
        # Canonical rational text is only needed for a mismatch.
        picture_n = q.numerator*p.denominator-p.numerator*q.denominator
        picture_d = q.denominator*p.denominator
        audio_n = b.numerator*a.denominator-a.numerator*b.denominator
        audio_d = b.denominator*a.denominator
        limit_n,limit_d=tolerance.numerator,tolerance.denominator
        if mode in ("absolute", "both"):
            for label,n,d in (("picture_ms",picture_n,picture_d),
                              ("audio_ms",audio_n,audio_d)):
                if abs(n)*limit_d > limit_n*d:
                    errors[label]=str(Fraction(n,d))
        if mode in ("relative", "both"):
            n=audio_n*picture_d-picture_n*audio_d
            d=audio_d*picture_d
            if abs(n)*limit_d > limit_n*d:
                errors["lag_ms"]=str(Fraction(n,d))
        if errors:
            issues.append({"id": key, "status": "mismatch", "delta_ms": errors})
    return {"matched": not issues, "mode": mode, "tolerance_ms": str(tolerance), "issues": issues}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference")
    parser.add_argument("candidate")
    parser.add_argument("--mode", required=True, choices=("relative", "absolute", "both"))
    parser.add_argument("--tolerance-ms", required=True)
    args = parser.parse_args(argv)
    try:
        result = compare(load(args.reference), load(args.candidate),
                         mode=args.mode, tolerance=args.tolerance_ms)
    except (OSError, ValueError, TypeError, ZeroDivisionError, RecursionError):
        print(json.dumps({"matched": None, "status": "review_unavailable"}))
        return 2
    print(json.dumps(result))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
