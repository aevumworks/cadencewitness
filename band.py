"""Combine optimal one-sided spacing certificates in a single witness."""
from fractions import Fraction
from trace import envelope, minimum_long_gaps, minimum_short_gaps, rational


def combine_gap_masks(bounds, minimum, maximum, short_mask, long_mask):
    """Retain the lower and upper bands except on their respective masks."""
    if not bounds:
        return []
    lower, upper = [bounds[0][0]], [bounds[0][1]]
    zero = Fraction(0)
    steps = [zero if i in short_mask else minimum for i in range(len(bounds)-1)]
    for i, (lo, hi) in enumerate(bounds[1:]):
        lower.append(max(lo, lower[-1]+steps[i]))
        upper.append(hi if i in long_mask else min(hi, upper[-1]+maximum))
        if lower[-1]>upper[-1]:
            raise ValueError("the supplied gap masks have no joint reconstruction")
    for i in range(len(upper)-2,-1,-1):
        upper[i]=min(upper[i],upper[i+1]-steps[i])
    return upper


def minimum_band_gaps(bounds, minimum, maximum, max_short=8):
    """Return the exact joint minimum, or a certified lower bound over budget."""
    minimum, maximum = rational(minimum), rational(maximum)
    if not 0 <= minimum <= maximum:
        raise ValueError("band must satisfy 0 <= minimum <= maximum")
    boxes = tuple((rational(lo),rational(hi)) for lo,hi in bounds)
    long = minimum_long_gaps(boxes, maximum)
    if long["status"]=="inconsistent":
        return long
    short = minimum_short_gaps(boxes, minimum, max_short)
    nlong = long["minimum_long_gaps"]
    if short["status"]=="over_budget":
        return dict(status="over_budget", lower_bound=short["lower_bound"]+nlong,
                    minimum_long_gaps=nlong)
    nshort = short["minimum_short_gaps"]
    witness = combine_gap_masks(boxes,minimum,maximum,
                                set(short["short_gap_indices"]),set(long["long_gap_indices"]))
    diffs = [b-a for a,b in zip(witness,witness[1:])]
    return dict(status="exact", minimum_out_of_band=nshort+nlong,
                independent_minima=dict(short=nshort,long=nlong),
                short_gap_indices=[i for i,d in enumerate(diffs) if d<minimum],
                long_gap_indices=[i for i,d in enumerate(diffs) if d>maximum],
                witness=witness)


def main():
    import argparse
    import json
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--min-gap-ms",required=True)
    cli.add_argument("--max-gap-ms",required=True)
    cli.add_argument("--error-ms",required=True)
    cli.add_argument("--short-budget",type=int,default=8)
    cli.add_argument("timestamps",nargs="+")
    args = cli.parse_args()
    try:
        answer=minimum_band_gaps(envelope(args.timestamps,args.error_ms),
                                 args.min_gap_ms,args.max_gap_ms,args.short_budget)
    except (ValueError,ZeroDivisionError) as e:
        cli.error(str(e))
    print(json.dumps(answer,default=str,indent=2,sort_keys=True))


if __name__=="__main__":
    main()
