"""Two contracts on an ideal fixed refresh grid, not a production ticker.

Tick zero is the common anchor. N intervals mean N+1 callbacks.
Strict schedules wait ceil(refresh/cap) ticks after each callback. The phase
schedule instead rounds each absolute ideal deadline up to the next tick;
its delay stays below one refresh interval but individual gaps can be short.
"""
import argparse
from fractions import Fraction
from itertools import islice
import json


def _rate(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, Fraction)):
        raise ValueError("rates must be integers, decimal strings or rational strings")
    try:
        result = Fraction(value)
    except (ValueError, ZeroDivisionError) as error:
        raise ValueError("invalid rate") from error
    if result <= 0:
        raise ValueError("rates must be positive")
    return result


def _measure(ticks, refresh, cap):
    period = 1000 / cap
    tick_ms = 1000 / refresh
    # On the fixed integer refresh grid a gap is short iff it is
    # strictly below the exact ceil(refresh/cap) threshold.
    step = refresh / cap
    threshold = -(-step.numerator // step.denominator)
    if len(ticks) < 2:
        raise ValueError("callbacks must occupy distinct increasing ticks")
    minimum = None
    short = 0
    previous = ticks[0]
    for current in islice(ticks, 1, None):
        gap = current - previous
        minimum = gap if minimum is None else min(minimum, gap)
        short += gap < threshold
        previous = current
    count = len(ticks)-1
    if minimum is None or minimum <= 0:
        raise ValueError("callbacks must occupy distinct increasing ticks")
    elapsed = ticks[-1] * tick_ms
    return {
        "ticks": ticks,
        "mean_hz": str(1000 * count / elapsed),
        "min_gap_ms": str(minimum * tick_ms),
        "short_gaps": short,
        "endpoint_error_ms": str(elapsed - count * period),
    }


def compare(refresh=60, cap=24, intervals=24):
    """Return exact rates and signed lateness (actual minus ideal, in ms)."""
    refresh, cap = _rate(refresh), _rate(cap)
    if cap > refresh:
        raise ValueError("mean target cannot exceed the fixed refresh rate")
    if type(intervals) is not int or intervals < 1:
        raise ValueError("intervals must be a positive integer")
    step = refresh / cap
    numerator, denominator = step.numerator, step.denominator
    threshold = -(-numerator // denominator)
    strict = [n * threshold for n in range(intervals + 1)]
    phase = [(n * numerator + denominator - 1) // denominator
             for n in range(intervals + 1)]
    return {
        "model": "ideal fixed refresh, one callback at most per tick",
        "refresh_hz": str(refresh),
        "cap_hz": str(cap),
        "intervals": intervals,
        "required_gap_ms": str(1000 / cap),
        "strict": _measure(strict, refresh, cap),
        "phase": _measure(phase, refresh, cap),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", default="60", help="refresh Hz, e.g. 60000/1001")
    parser.add_argument("--cap", default="24", help="target Hz, at most refresh")
    parser.add_argument("--intervals", type=int, default=24, help="gaps after tick zero")
    args = parser.parse_args()
    try:
        result = compare(args.refresh, args.cap, args.intervals)
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(result, sort_keys=True, indent=2))
