import unittest
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

from trace import envelope, minimum_long_gaps

C = [34, 34, 33, 33, 33, 33]
S = [34, 33, 34, 33, 33, 33]

def trace(gaps):
    xs = [1000]
    for gap in gaps:
        xs.append(xs[-1] + gap)
    return xs

def integer_oracle(bounds, cap):
    # On this integer input lattice, flooring a real witness preserves every
    # satisfied bound and every unrelaxed gap. Integer optima are exact here.
    states = {}
    for i, (lo, hi) in enumerate(bounds):
        new = {}
        for x in range(lo, hi+1):
            if i == 0:
                new[x] = 0
            else:
                options = [cost + (x-y > cap) for y, cost in states.items() if y <= x]
                if options:
                    new[x] = min(options)
        states = new
    return min(states.values(), default=None) if bounds else 0

class LongGapsTests(unittest.TestCase):
    def validate(self, bounds, cap, result):
        xs = result["witness"]
        self.assertEqual(len(xs), len(bounds))
        self.assertTrue(all(lo<=x<=hi for (lo,hi),x in zip(bounds,xs)))
        self.assertEqual(xs, sorted(xs))
        actual = [i for i,(a,b) in enumerate(zip(xs,xs[1:])) if b-a>cap]
        certs = result["certificates"]
        self.assertEqual(actual, result["long_gap_indices"])
        self.assertEqual(len(actual), len(certs))
        self.assertEqual(len(actual), result["minimum_long_gaps"])
        end = 0
        for c in certs:
            a,b = c["start_index"],c["end_index"]
            self.assertTrue(end <= a < b < len(bounds))
            self.assertEqual(c["necessary"],bounds[b][0]-bounds[a][1])
            self.assertEqual(c["allowed"],(b-a)*cap)
            self.assertGreater(c["necessary"],c["allowed"])
            end = b

    def test_matched_pair(self):
        xs,ys = trace(C+S),trace(C+C)
        self.assertEqual([(i,b-a) for i,(a,b) in enumerate(zip(xs,ys)) if a!=b],[(8,1)])
        for stamps,want in ((xs,1),(ys,2),(trace(S+S),0)):
            bounds = envelope(stamps,".5")
            cap = F(100,3)
            result = minimum_long_gaps(bounds, cap)
            self.validate(bounds,cap,result)
            self.assertEqual(result["minimum_long_gaps"],want)
            self.assertTrue(all(right[0]-left[1] <= cap for left,right in zip(bounds,bounds[1:])))

    def test_exhaustive_integer_oracle(self):
        windows = [(a,b) for a in range(4) for b in range(a,4)]
        for bounds in product(windows,repeat=4):
            for cap in range(4):
                got = minimum_long_gaps(bounds,cap)
                want = integer_oracle(bounds,cap)
                if want is None:
                    self.assertEqual(got,{"status":"inconsistent"})
                else:
                    self.assertEqual(got["minimum_long_gaps"],want)
                    self.validate(bounds,cap,got)

    def test_closed_edges_and_movable_violation(self):
        for bounds, cap, count in (([],0,0), ([(2,3)],0,0),
                ([(0,0),(1,1)],1,0), ([(0,0),(1,1)],0,1),
                ([(0,0),(0,4),(4,4)],1,1)):
            result = minimum_long_gaps(bounds,cap)
            self.validate(bounds,cap,result)
            self.assertEqual(result["minimum_long_gaps"],count)
        self.assertEqual(minimum_long_gaps([(3,4),(0,2)],1)["status"],"inconsistent")
        with self.assertRaises(ValueError):
            minimum_long_gaps([(1,0)],1)
        with self.assertRaises(ValueError):
            minimum_long_gaps([(0,1)],-1)

    def test_cli(self):
        script = Path(__file__).with_name("trace.py")
        cmd = [sys.executable, str(script), "--error-ms", "0", "--max-gap-ms", "1"]
        result = subprocess.run(cmd+["--input","-"],input="0\n1\n3\n",text=True,capture_output=True,check=True)
        self.assertEqual(json.loads(result.stdout)["minimum_long_gaps"],1)
        forbidden = subprocess.run(cmd+["--count-short","0","0"],text=True,capture_output=True)
        self.assertEqual(forbidden.returncode,2)
