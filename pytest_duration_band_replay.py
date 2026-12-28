"""Compare native pytest timedelta tolerance with an independently exact integer oracle."""
from datetime import timedelta
from fractions import Fraction
import json
import pytest
from duration_band_receipt import exact


def replay():
    cases=[]
    for relative in ("0.0005","0.001","0.002"):
        rel=Fraction(relative)
        counts={"comparisons":0,"false_positives":0,"false_negatives":0}
        for n in range(-2500,2501):
            expected=timedelta(microseconds=n)
            for delta in range(-3,4):
                actual=timedelta(microseconds=n+delta)
                oracle=abs(delta)*rel.denominator<=abs(n)*rel.numerator
                assert exact(n,n+delta,rel,Fraction(0))==oracle
                native=bool(actual==pytest.approx(expected,rel=float(relative),abs=timedelta(0)))
                counts["comparisons"]+=1
                counts["false_positives"]+=int(native and not oracle)
                counts["false_negatives"]+=int(oracle and not native)
        cases.append({"relative_decimal":relative,**counts})
    control=timedelta(microseconds=601)==pytest.approx(timedelta(microseconds=600),rel=.001,abs=timedelta(0))
    assert control and sum(c["false_positives"] for c in cases)>0
    return {"pytest":pytest.__version__,"unit":"microseconds","relative_only":True,"cases":cases,
            "reported_600_to_601_native":bool(control),"reported_600_to_601_exact":False}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
