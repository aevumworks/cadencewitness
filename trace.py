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

def main():
    import argparse,json
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("timestamps",nargs="+",help="observed callback times, in milliseconds")
    mode=cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--error-ms",help="maximum absolute timestamp error")
    mode.add_argument("--sensitivity",action="store_true",
                      help="report exact error thresholds instead of one verdict")
    cli.add_argument("--min-gap-ms",required=True,help="required gap, decimal or exact fraction")
    a=cli.parse_args()
    try:
        if a.sensitivity:
            result=sensitivity(a.timestamps,a.min_gap_ms)
        else:
            result=classify(envelope(a.timestamps,a.error_ms),a.min_gap_ms)
    except (ValueError,ZeroDivisionError) as e:
        cli.error(str(e))
    print(json.dumps(result,default=str,indent=2,sort_keys=True))

if __name__=="__main__":
    main()
