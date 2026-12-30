"""Time exact short-gap diagnostics on invented absolute callback timestamps."""
import hashlib,json
from time import perf_counter
from trace import minimum_short_gaps

def replay():
    rows=[]
    for count in (0,3):
        vals=[i*10-sum(5 for p in [1000,4000,7000][:count] if p<=i) for i in range(10000)]
        start=perf_counter()
        result=minimum_short_gaps([(v,v) for v in vals],10,32)
        elapsed=perf_counter()-start
        assert result["witness"]==vals and result["minimum_short_gaps"]==count
        rows.append({"points":len(vals),"budget":32,"known_short_gaps":count,
            "witness_matches":True,"sha256":hashlib.sha256(json.dumps(result,default=str,sort_keys=True).encode()).hexdigest(),
            "seconds":elapsed})
    return rows
if __name__=="__main__": print(json.dumps(replay(),indent=2))
