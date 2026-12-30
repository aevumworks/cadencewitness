"""Check declared frame delays and compute nearest cumulative GIF delay boundaries."""
import argparse,json
from pathlib import Path

def validate(delays):
    if not isinstance(delays,list) or not 1<=len(delays)<=256 or any(type(x) is not int or not 1<=x<=655350 for x in delays):
        raise ValueError("positive bounded integer millisecond delays required")

def quantize_gif(delays):
    validate(delays)
    total=previous=0;result=[]
    for duration in delays:
        total+=duration
        boundary=((total+5)//10)*10
        step=boundary-previous
        if not 10<=step<=655350:
            raise ValueError("nearest cumulative schedule cannot represent a positive GIF delay")
        result.append(step);previous=boundary
    return result

def quantize_gif_constrained(delays):
    """Nearest feasible total, then minimum worst cumulative error.

    Each GIF frame must have 1..65535 centiseconds. Feasible cumulative
    ticks form contiguous integer intervals: advancing by a permitted
    delay and intersecting with the boundary error band preserves that
    property. Binary search the smallest feasible integer-ms error,
    then reconstruct one deterministic schedule backwards.
    """
    validate(delays)
    maximum=65535
    prefix=[]
    total=0
    for duration in delays:
        total+=duration
        prefix.append(total)
    n=len(prefix)
    final=min(n*maximum,max(n,(total+5)//10))
    def feasible(error):
        ranges=[(0,0)]
        for i,boundary in enumerate(prefix):
            lo,hi=ranges[-1]
            lo=max(lo+1,(boundary-error+9)//10)
            hi=min(hi+maximum,(boundary+error)//10)
            if i==n-1:
                lo=max(lo,final);hi=min(hi,final)
            if lo>hi:return None
            ranges.append((lo,hi))
        return ranges
    low,high=0,total+n*maximum*10
    while low<high:
        mid=(low+high)//2
        if feasible(mid) is None:low=mid+1
        else:high=mid
    ranges=feasible(low)
    current=final
    out=[]
    for i in range(n,0,-1):
        lo,hi=ranges[i-1]
        lo=max(lo,current-maximum)
        hi=min(hi,current-1)
        wanted=(prefix[i-2]+5)//10 if i>1 else 0
        previous=min(hi,max(lo,wanted))
        out.append((current-previous)*10)
        current=previous
    return out[::-1]

def compare(approved,observed):
    validate(approved)
    if not isinstance(observed,list) or len(observed)!=len(approved):
        return {"matched":False,"state":"different_frame_count"}
    if any(x is None for x in observed):
        return {"matched":False,"state":"unavailable_delay"}
    if any(type(x) is not int or not 0<=x<=655350 for x in observed):
        raise ValueError("bounded declared millisecond delays required")
    errors=[];diff=0
    for a,b in zip(approved,observed):
        diff+=b-a;errors.append(diff)
    return {"matched":approved==observed,"state":"observed",
            "approved_total_ms":sum(approved),"observed_total_ms":sum(observed),
            "final_drift_ms":diff,"max_abs_boundary_error_ms":max(map(abs,errors)),
            "boundary_errors_ms":errors,"different_frames":sum(a!=b for a,b in zip(approved,observed))}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("observed",type=Path,nargs="?")
    group=p.add_mutually_exclusive_group()
    group.add_argument("--quantize-gif",action="store_true")
    group.add_argument("--quantize-gif-constrained",action="store_true");a=p.parse_args()
    def read(path):
        with path.open("rb") as f:raw=f.read(16385)
        if len(raw)>16384:raise ValueError("delay evidence too large")
        return json.loads(raw)
    try:
        x=read(a.approved)
        if a.quantize_gif or a.quantize_gif_constrained:
            if a.observed is not None:raise ValueError("choose one operation")
            r={"delays_ms":quantize_gif_constrained(x) if a.quantize_gif_constrained else quantize_gif(x)}
        else:
            if a.observed is None:raise ValueError("observed delays required")
            r=compare(x,read(a.observed))
    except (ValueError,OSError,TypeError,RecursionError):p.exit(2,"animation delay evidence unavailable\n")
    print(json.dumps(r,sort_keys=True))
    return 0 if a.quantize_gif or a.quantize_gif_constrained or r["matched"] else 2 if r["state"]=="unavailable_delay" else 1
if __name__=="__main__":raise SystemExit(main())
