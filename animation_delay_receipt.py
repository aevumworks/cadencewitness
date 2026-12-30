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
    p.add_argument("--quantize-gif",action="store_true");a=p.parse_args()
    def read(path):
        with path.open("rb") as f:raw=f.read(16385)
        if len(raw)>16384:raise ValueError("delay evidence too large")
        return json.loads(raw)
    try:
        x=read(a.approved)
        if a.quantize_gif:
            if a.observed is not None:raise ValueError("choose one operation")
            r={"delays_ms":quantize_gif(x)}
        else:
            if a.observed is None:raise ValueError("observed delays required")
            r=compare(x,read(a.observed))
    except (ValueError,OSError,TypeError,RecursionError):p.exit(2,"animation delay evidence unavailable\n")
    print(json.dumps(r,sort_keys=True))
    return 0 if a.quantize_gif or r["matched"] else 2 if r["state"]=="unavailable_delay" else 1
if __name__=="__main__":raise SystemExit(main())
