"""Check integer-microsecond duration pairs against exact decimal tolerance bands.

Local CPython 3.12, 60,000 rows, full receipts equal to c82fec6:
repeated bands median of three computations 0.896 to 0.473 s,
additional traced peak 63,330,899 to 43,969,647 bytes. Distinct bands
1.153 to 0.966 s; peak 65,422,104 to 44,150,243 bytes.
Bytes already allocated; benchmark includes JSON parsing and validation,
not external execution or overall process RSS.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
from fractions import Fraction
from functools import lru_cache

MAX_BYTES=8*1024*1024
MAX_ROWS=100_000
SCHEMA="cadencewitness.duration-band.v1"


def sha(raw):return hashlib.sha256(raw).hexdigest()


def integer(x):
    if type(x) is not str or not re.fullmatch(r"0|-?[1-9][0-9]{0,18}",x):raise ValueError("canonical microsecond integer")
    n=int(x)
    if not -(1<<63)<=n<(1<<63):raise ValueError("signed 64-bit duration")
    return n


def tolerance(x):
    if type(x) is not str or not re.fullmatch(r"(?:0|[1-9][0-9]{0,18})(?:\.[0-9]{1,18})?",x):
        raise ValueError("nonnegative decimal tolerance")
    return Fraction(x)


def exact(expected,actual,rel,absolute):
    """Use a fixed reference, max(relative, absolute), inclusive exact boundary."""
    if type(expected) is type(actual) is int and type(rel) is type(absolute) is Fraction:
        delta=abs(actual-expected)
        return (delta*rel.denominator<=abs(expected)*rel.numerator
                or delta*absolute.denominator<=absolute.numerator)
    return abs(actual-expected)<=max(abs(expected)*rel,absolute)


def parse(raw):
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d:raise ValueError("duplicate member")
            d[k]=v
        return d
    if len(raw)>MAX_BYTES:raise ValueError("byte budget")
    return json.loads(raw.decode("utf8"),object_pairs_hook=unique)


def rows(raw,fields):
    o=parse(raw)
    if (type(o) is not dict or set(o)!={"schema","rows"} or o["schema"]!=SCHEMA
            or type(o["rows"]) is not list or not 1<=len(o["rows"])<=MAX_ROWS):
        raise ValueError("manifest schema")
    d={}
    for r in o["rows"]:
        if type(r) is not dict or set(r)!={"id",*fields} or type(r["id"]) is not str or not re.fullmatch("[A-Za-z0-9_-]{1,128}",r["id"]) or r["id"] in d:
            raise ValueError("unique duration identity required")
        d[r["id"]]=r
    return d


def review(approved,observed,pin):
    if sha(approved)!=pin:raise ValueError("approved pin")
    a=rows(approved,("expected_us","rel","abs_us"));b=rows(observed,("actual_us",))
    # Convert the validated row rosters in place; repeated literal decimal
    # bands use a bounded per-review cache. There is no cross-review state.
    cached=lru_cache(maxsize=256)(tolerance)
    def decimal(value):
        if type(value) is not str:raise ValueError("nonnegative decimal tolerance")
        return cached(value)
    for k,r in a.items():
        a[k]=(integer(r["expected_us"]),decimal(r["rel"]),decimal(r["abs_us"]))
    for k,r in b.items():
        b[k]=integer(r["actual_us"])
    expected,actual=a,b
    failures=[]
    for ordinal,(k,(ref,r,absolute)) in enumerate(expected.items()):
        if k not in actual:failures.append({"approved_ordinal":ordinal,"reason":"missing"});continue
        if not exact(ref,actual[k],r,absolute):
            failures.append({"approved_ordinal":ordinal,"reason":"outside_band"})
    extra=len(actual.keys()-expected.keys())
    return {"matched":not(failures or extra),"approved_sha256":pin,"observed_sha256":sha(observed),
            "approved_rows":len(a),"observed_rows":len(b),"unexpected_rows":extra,"rejected":failures}


def read(p):
    with p.open("rb") as f:return f.read(MAX_BYTES+1)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("approved",type=Path);p.add_argument("observed",type=Path)
    p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:r=review(read(a.approved),read(a.observed),a.require_approved_sha256)
    except (ValueError,OSError,TypeError,RecursionError):p.exit(2,"duration-band evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
