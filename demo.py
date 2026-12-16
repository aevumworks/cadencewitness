"""Reproduce the README's two traces with equal gap histograms."""
from collections import Counter
from fractions import Fraction
import json
from trace import classify,envelope

SPREAD=[1000,1033,1067,1100,1133,1167,1200]
CLUSTERED=[1000,1033,1066,1099,1132,1166,1200]
MIN_GAP=Fraction(100,3)

def readout(timestamps):
    gaps=[b-a for a,b in zip(timestamps,timestamps[1:])]
    return {
        "reported_ms":timestamps, "gap_histogram_ms":Counter(gaps),
        "observed_endpoint_rate_hz":Fraction(1000*len(gaps),sum(gaps)),
        "classification":classify(envelope(timestamps,".5"),MIN_GAP),
    }

if __name__=="__main__":
    print(json.dumps({"spread":readout(SPREAD),"clustered":readout(CLUSTERED)},
                     sort_keys=True,indent=2,default=str))
