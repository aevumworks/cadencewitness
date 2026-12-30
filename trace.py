"""Classify callback traces under explicit rational timestamp uncertainty."""
from collections import deque
from fractions import Fraction

def rational(x):
    if type(x) not in (str, int, Fraction):
        raise ValueError("use exact rational strings or integers, not floats")
    return Fraction(x)

def _earliest(bounds, gap):
    values=[]
    j=0
    for i,(lo,hi) in enumerate(bounds):
        if i==0 or lo>values[-1]+gap:
            t=lo
            j=i
        else:
            t=values[-1]+gap
        if t>hi:
            return None, {
                "start_index":j,
                "end_index":i,
                "available":hi-bounds[j][0],
                "required":(i-j)*gap,
            }
        values.append(t)
    return values,None

def shortest_conflict(bounds, gap):
    # Track nondominated earlier lower bounds after subtracting elapsed gap.
    # Pop front on the first violation: a later end cannot shorten that span.
    starts=deque()
    best=None
    for i,(lo,hi) in enumerate(bounds):
        cutoff=hi-i*gap
        while starts and starts[0][1]>cutoff:
            j,_=starts.popleft()
            candidate=(i-j,j,i)
            if best is None or candidate<best:
                best=candidate
        lower=lo-i*gap
        while starts and starts[-1][1]<=lower:
            starts.pop()
        starts.append((i,lower))
    if best is None:
        return None
    span,j,i=best
    return dict(start_index=j,end_index=i,available=bounds[i][1]-bounds[j][0],required=span*gap)

def classify(bounds, minimum):
    """Closed independent absolute-time bounds; callbacks must be nondecreasing.

    'inconsistent': no monotone underlying trace, even without a cap.
    'violation': every monotone underlying trace violates the minimum gap.
    'ambiguous': both compliant and violating underlying traces exist.
    'compliant': every monotone underlying trace meets the gap.
    """
    bounds=tuple((rational(lo),rational(hi)) for lo,hi in bounds)
    minimum=rational(minimum)
    if minimum<0 or any(lo>hi for lo,hi in bounds):
        raise ValueError("minimum must be nonnegative and lower bounds <= upper bounds")
    earliest,error=_earliest(bounds,Fraction(0))
    if error:
        return dict(verdict="inconsistent",certificate=shortest_conflict(bounds,0))
    fits,error=_earliest(bounds,minimum)
    if error:
        return dict(verdict="violation",certificate=shortest_conflict(bounds,minimum),
                    pairwise_possible=all(b[1]-a[0]>=minimum for a,b in zip(bounds,bounds[1:])))
    ub=[None]*len(bounds)
    for i in range(len(bounds)-1,-1,-1):
        hi=bounds[i][1]
        ub[i]=min(hi,ub[i+1]) if i+1<len(bounds) else hi
    for i,(top,base) in enumerate(zip(ub,earliest[1:])):
        # The end value of a prefix can be moved up to top; the start
        # value of a suffix can be moved down to base (subject to joining).
        a=min(top,base)
        if base-a<minimum:
            counterexample=earliest[:i]+[a,base]+ub[i+2:]
            return dict(verdict="ambiguous",compliant_witness=fits,
                        violating_witness=counterexample,short_gap_index=i)
    return dict(verdict="compliant",compliant_witness=fits)

def envelope(timestamps, uncertainty):
    delta=rational(uncertainty)
    if delta<0:
        raise ValueError("uncertainty must be nonnegative")
    return [(t-delta,t+delta) for t in map(rational,timestamps)]

def sensitivity(timestamps, minimum):
    """Exact common absolute-error thresholds, without estimating clock error.

    The guarantee distinguishes no nonnegative radius, all consistent
    radii, and a finite inclusive radius.
    """
    centers = tuple(map(rational, timestamps))
    minimum = rational(minimum)
    if minimum < 0:
        raise ValueError("minimum must be nonnegative")

    def needed(gap):
        radius = Fraction(0)
        peak = None
        endpoint = None
        certificate = None
        for i, center in enumerate(centers):
            offset = center - i * gap
            if peak is None or offset > peak:
                peak, endpoint = offset, i
            else:
                candidate = (peak - offset) / 2
                if candidate > radius:
                    radius, certificate = candidate, (endpoint, i)
        return radius, certificate

    consistent, ordering_span = needed(Fraction(0))
    possible, required_span = needed(minimum)
    guarantee = {"kind": "all_consistent"}
    if minimum and len(centers) > 1:
        radius = (min(b-a for a,b in zip(centers, centers[1:])) - minimum) / 2
        guarantee = ({"kind": "none"} if radius < 0 else
                     {"kind": "bounded", "through_ms": radius})
    return dict(consistent_from_ms=consistent,
                compliant_possible_from_ms=possible,
                compliant_guarantee=guarantee,
                ordering_span=ordering_span,
                required_span=required_span)

def minimum_short_gaps(bounds, minimum, max_short=8):
    """Find the fewest short gaps, or a certified lower bound past budget.

    Bounds are closed; a gap is short only when strictly less than minimum.
    The exact result contains one nondecreasing witness. The search uses
    O(n*(max_short+1)) time and at most one byte per reconstruction state,
    in addition to the input and witness.
    """
    bounds = tuple((rational(lo), rational(hi)) for lo, hi in bounds)
    minimum = rational(minimum)
    if minimum < 0 or any(lo > hi for lo, hi in bounds):
        raise ValueError("minimum must be nonnegative and lower bounds <= upper bounds")
    if type(max_short) is not int or max_short < 0:
        raise ValueError("max_short must be a nonnegative integer")

    monotone, _ = _earliest(bounds, Fraction(0))
    if monotone is None:
        return {"status": "inconsistent"}
    if len(bounds) < 2 or minimum == 0:
        return {"status": "exact", "minimum_short_gaps": 0,
                "witness": monotone, "short_gap_indices": []}

    hard_witness, _ = _earliest(bounds, minimum)
    if hard_witness is not None:
        return {"status": "exact", "minimum_short_gaps": 0,
                "witness": hard_witness, "short_gap_indices": []}
    limit = min(max_short, len(bounds) - 1)
    if limit == 0:
        return {"status": "over_budget", "lower_bound": 1}

    def search(width_limit):
        previous = [bounds[0][0]]
        choices = [bytearray(1)]
        for i, (lo, hi) in enumerate(bounds[1:], 1):
            width = min(width_limit, i) + 1
            current = [None] * width
            row = bytearray(width)
            for k in range(width):
                hard = previous[k] if k < len(previous) else None
                soft = previous[k - 1] if k else None
                hard = max(lo, hard + minimum) if hard is not None else None
                soft = max(lo, soft) if soft is not None else None
                if hard is not None and (soft is None or hard <= soft):
                    if hard <= hi:
                        current[k], row[k] = hard, 1
                elif soft is not None and soft <= hi:
                    current[k], row[k] = soft, 2
            if not any(row):
                return None
            previous = current
            choices.append(row)
        return previous, choices

    # A state with k relaxed gaps depends only on states k and k-1.
    # Narrower searches retain identical choices for any feasible k,
    # so widen until the optimum is admitted, not the maximum budget.
    width_limit = 1
    while True:
        answer = search(width_limit)
        if answer is not None:
            previous, choices = answer
            break
        if width_limit == limit:
            return {"status": "over_budget", "lower_bound": limit + 1}
        width_limit = min(limit, width_limit * 2)

    count = next(k for k, value in enumerate(previous) if value is not None)
    k = count
    relaxed = set()
    for i in range(len(bounds) - 1, 0, -1):
        if choices[i][k] == 2:
            relaxed.add(i - 1)
            k -= 1

    witness = [bounds[0][0]]
    for i, (lo, _) in enumerate(bounds[1:]):
        witness.append(max(lo, witness[-1] + (0 if i in relaxed else minimum)))
    short = [i for i, (a, b) in enumerate(zip(witness, witness[1:]))
             if b - a < minimum]
    return {"status": "exact", "minimum_short_gaps": count,
            "witness": witness, "short_gap_indices": short}

def minimum_long_gaps(bounds, maximum):
    """Exactly minimize gaps strictly greater than maximum, in linear scans.

    A nondecreasing reconstruction provides the upper bound. Disjoint
    sample spans each forcing a long gap certify the matching lower bound.
    Indices are zero-based, and a span covers the edges start..end-1.
    """
    maximum = rational(maximum)
    if maximum < 0:
        raise ValueError("maximum must be nonnegative")
    bounds = tuple((rational(lo), rational(hi)) for lo, hi in bounds)
    if any(lo > hi for lo, hi in bounds):
        raise ValueError("lower bounds must not exceed upper bounds")
    maxima = []
    certificates = []
    if bounds:
        floor, top = bounds[0]
        start = 0
        maxima.append(top)
        for i, (lo, hi) in enumerate(bounds[1:], 1):
            floor = max(floor, lo)
            if floor > hi:
                return {"status": "inconsistent"}
            step = top + maximum
            if step < floor:
                # Its previous prefix maximum was achievable. No allowed
                # incoming edge reaches this window, so spend one gap here.
                certificates.append(dict(start_index=start, end_index=i,
                    necessary=lo-bounds[start][1], allowed=(i-start)*maximum))
                start, top = i, hi
            elif hi <= step:
                start, top = i, hi
            else:
                top = step
            maxima.append(top)

        # Backtrack a feasible prefix endpoint; taking the maximum allowed
        # by the next value preserves bounds and all retained gap caps.
        for i in range(len(maxima)-2, -1, -1):
            maxima[i] = min(maxima[i], maxima[i+1])
    long = [i for i, (a, b) in enumerate(zip(maxima, maxima[1:])) if b-a > maximum]
    return dict(status="exact", minimum_long_gaps=len(certificates),
                witness=maxima, long_gap_indices=long, certificates=certificates)

def read_timestamps(lines):
    """Read one exact timestamp per line, in collection order."""
    stamps = []
    for n, line in enumerate(lines, 1):
        if n == 1:
            line = line.removeprefix("\ufeff")
        try:
            stamps.append(rational(line.strip()))
        except (ValueError, ZeroDivisionError) as e:
            raise ValueError(f"invalid timestamp on input line {n}") from e
    if not stamps:
        raise ValueError("input must contain at least one timestamp")
    return stamps

def main():
    import argparse,json,sys
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("timestamps",nargs="*",help="observed callback times, in milliseconds")
    cli.add_argument("--input",metavar="PATH",
                     help="read one timestamp per line from a UTF-8 file, or - for stdin")
    mode=cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--error-ms",help="maximum absolute timestamp error")
    mode.add_argument("--sensitivity",action="store_true",
                      help="report exact error thresholds instead of one verdict")
    gap=cli.add_mutually_exclusive_group(required=True)
    gap.add_argument("--min-gap-ms",help="required minimum gap, decimal or exact fraction")
    gap.add_argument("--max-gap-ms",help="count unavoidable gaps above this threshold exactly")
    cli.add_argument("--count-short",type=int,metavar="BUDGET",
                     help="with --error-ms, find the minimum count through this budget")
    a=cli.parse_args()
    if a.max_gap_ms is not None and (a.sensitivity or a.count_short is not None):
        cli.error("--max-gap-ms requires --error-ms and cannot be used with --count-short")
    if a.input is not None and a.timestamps:
        cli.error("use positional timestamps or --input, not both")
    if a.input is None and not a.timestamps:
        cli.error("supply positional timestamps or --input")
    try:
        stamps = a.timestamps
        if a.input == "-":
            sys.stdin.reconfigure(encoding="utf-8")
            stamps = read_timestamps(sys.stdin)
        elif a.input is not None:
            with open(a.input, encoding="utf-8") as stream:
                stamps = read_timestamps(stream)
        if a.sensitivity:
            if a.count_short is not None:
                cli.error("--count-short requires --error-ms")
            result=sensitivity(stamps,a.min_gap_ms)
        else:
            bounds=envelope(stamps,a.error_ms)
            if a.max_gap_ms is not None:
                result=minimum_long_gaps(bounds,a.max_gap_ms)
            elif a.count_short is not None:
                result=minimum_short_gaps(bounds,a.min_gap_ms,a.count_short)
            else:
                result=classify(bounds,a.min_gap_ms)
    except (OSError,ValueError,ZeroDivisionError) as e:
        cli.error(str(e))
    print(json.dumps(result,default=str,indent=2,sort_keys=True))

if __name__=="__main__":
    main()
