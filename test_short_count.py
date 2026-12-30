from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import unittest

from trace import envelope, minimum_short_gaps


def samples(gaps):
    out = [1000]
    for g in gaps:
        out.append(out[-1] + g)
    return out


class MinimumShortTest(unittest.TestCase):
    def test_matched_pair_and_budget(self):
        clustered = [33, 33, 33, 33, 34, 34]
        spread = [33, 34, 33, 33, 34, 33]
        for tail, expected in [(spread, 1), (clustered, 2)]:
            bounds = envelope(samples(clustered + tail), ".5")
            for budget in range(4):
                got = minimum_short_gaps(bounds, "100/3", budget)
                if budget < expected:
                    self.assertEqual(got, {"status": "over_budget",
                                           "lower_bound": budget + 1})
                else:
                    self.assertEqual(got["status"], "exact")
                    self.assertEqual(got["minimum_short_gaps"], expected)
                    witness = got["witness"]
                    self.assertEqual(len(witness), len(bounds))
                    self.assertTrue(all(lo <= x <= hi
                                        for x, (lo, hi) in zip(witness, bounds)))
                    gaps = [b-a for a, b in zip(witness, witness[1:])]
                    self.assertTrue(all(d >= 0 for d in gaps))
                    self.assertEqual(got["short_gap_indices"],
                                     [i for i, d in enumerate(gaps) if d < F(100, 3)])

    def test_independent_discrete_oracle(self):
        boxes = [(lo, hi) for lo in range(3) for hi in range(lo, 3)]
        for n in range(5):
            for bounds in product(boxes, repeat=n):
                clocks = product(*(range(lo, hi+1) for lo, hi in bounds))
                valid = [[b-a for a, b in zip(trace, trace[1:])]
                         for trace in clocks]
                valid = [gaps for gaps in valid if all(x >= 0 for x in gaps)]
                for t in range(4):
                    got = minimum_short_gaps(bounds, t, n)
                    if not valid:
                        self.assertEqual(got, {"status": "inconsistent"})
                        continue
                    expect = min(sum(gap < t for gap in gaps) for gaps in valid)
                    self.assertEqual(got["minimum_short_gaps"], expect)

    def test_cli_and_large_bounded_input(self):
        script = Path(__file__).with_name("trace.py")
        base = [sys.executable, str(script), "--min-gap-ms", "2", "0", "1", "2"]
        data = json.loads(subprocess.check_output(base + ["--error-ms", "0",
                                                          "--count-short", "1"]))
        self.assertEqual(data, {"status": "over_budget", "lower_bound": 2})
        bad = subprocess.run(base + ["--sensitivity", "--count-short", "1"],
                             capture_output=True)
        self.assertEqual(bad.returncode, 2)
        self.assertEqual(minimum_short_gaps(((i, i) for i in range(5000)), 1, 0)
                         ["minimum_short_gaps"], 0)

    def test_validation_and_zero_gap(self):
        self.assertEqual(minimum_short_gaps([(3, 4), (0, 1)], 0, 0),
                         {"status": "inconsistent"})
        for gap, budget in [(-1, 0), (0, -1), (0, False), (0.5, 1)]:
            with self.assertRaises(ValueError):
                minimum_short_gaps([], gap, budget)

    def test_adaptive_width_preserves_optimum_and_witness(self):
        for count in (0,1,3,7):
            chosen=[10,20,30,40,50,60,70][:count]
            vals=[i*10-sum(5 for p in chosen if p<=i) for i in range(100)]
            bounds=[(v,v) for v in vals]
            for budget in (0,1,2,3,4,7,8,32):
                result=minimum_short_gaps(bounds,10,budget)
                if budget<count:
                    self.assertEqual(result,{"status":"over_budget","lower_bound":budget+1})
                else:
                    self.assertEqual(result["minimum_short_gaps"],count)
                    self.assertEqual(result["witness"],vals)
                    self.assertEqual(result["short_gap_indices"],[i-1 for i in chosen])
