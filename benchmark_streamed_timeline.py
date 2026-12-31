"""Measure only native-framehash text acceptance, not video decoding."""
from fractions import Fraction
import hashlib
import json
import tempfile
import time
import tracemalloc

from frame_repeats import parse_framehash, report
from timeline_receipt import compare, compare_framehash_streams


def replay(n=50000):
    before=[Fraction(i) for i in range(n)]
    after=[Fraction(i+int(i>=n//2)) for i in range(n)]
    with tempfile.TemporaryFile(mode="w+t",encoding="utf-8",newline=None) as a, tempfile.TemporaryFile(mode="w+t",encoding="utf-8",newline=None) as b:
        for f in (a,b):
            f.write("#hash: SHA256\n#tb 0: 1/1000\n")
        for i in range(n):
            h=hashlib.sha256(str(i).encode()).hexdigest()
            a.write(f"0, {i}, {i}, 1, 16, {h}\n")
            t=i+int(i>=n//2)
            b.write(f"0, {t}, {t}, 1, 16, {h}\n")
        def materialized():
            a.seek(0);b.seek(0)
            p,q=parse_framehash(a.read()),parse_framehash(b.read())
            report(before,*p);report(after,*q)
            return compare(p,q)
        def streamed():
            a.seek(0);b.seek(0)
            return compare_framehash_streams(before,a,after,b)
        result={}
        reports=[]
        for name,fn in (("materialized",materialized),("streamed",streamed)):
            t=time.perf_counter();r=fn();elapsed=time.perf_counter()-t
            tracemalloc.start();check=fn();_,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
            assert r==check
            reports.append(r);result[name]={"seconds":round(elapsed,6),"peak_traced_bytes":peak}
        assert reports[0]==reports[1]
        return {"frames_per_file":n,"receipt":reports[0],"measurements":result}


if __name__=="__main__":
    print(json.dumps(replay(),sort_keys=True,indent=2))
