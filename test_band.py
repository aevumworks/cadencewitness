import unittest
from fractions import Fraction as F
from itertools import product

from band import minimum_band_gaps
from trace import envelope


def oracle(bounds, minimum, maximum):
    states={}
    for i,(lo,hi) in enumerate(bounds):
        nxt={}
        for x in range(lo,hi+1):
            options=([0] if i==0 else
                     [cost+(not minimum<=x-y<=maximum)
                      for y,cost in states.items() if y<=x])
            if options:
                nxt[x]=min(options)
        states=nxt
    return min(states.values(),default=None) if bounds else 0


class BandTests(unittest.TestCase):
    def test_exhaustive_against_joint_oracle(self):
        boxes=[(a,b) for a in range(4) for b in range(a,4)]
        for bounds in product(boxes,repeat=4):
            for a,b in ((0,0),(0,1),(1,1),(1,2),(2,2),(2,3)):
                want=oracle(bounds,a,b)
                got=minimum_band_gaps(bounds,a,b,max_short=3)
                if want is None:
                    self.assertEqual(got,{"status":"inconsistent"})
                    continue
                self.assertEqual(got["minimum_out_of_band"],want)
                xs=got["witness"]
                self.assertEqual(xs,sorted(xs))
                self.assertEqual(len(xs),len(bounds))
                self.assertTrue(all(lo<=x<=hi for x,(lo,hi) in zip(xs,bounds)))
                ds=[y-x for x,y in zip(xs,xs[1:])]
                self.assertEqual(got["short_gap_indices"], [i for i,d in enumerate(ds) if d<a])
                self.assertEqual(got["long_gap_indices"], [i for i,d in enumerate(ds) if d>b])
                self.assertEqual(sum(not a<=d<=b for d in ds),want)
                self.assertEqual(sum(got["independent_minima"].values()),want)

    def test_mixed_and_budget(self):
        facts=[(0,0),(0,1),(10,10),(13,13)]
        full=minimum_band_gaps(facts,2,3)
        self.assertEqual(full["minimum_out_of_band"],2)
        self.assertEqual(full["independent_minima"],{"short":1,"long":1})
        self.assertEqual(minimum_band_gaps(facts,2,3,0),
                         {"status":"over_budget","lower_bound":2,"minimum_long_gaps":1})
        exact=minimum_band_gaps(envelope(["0","1/3","2/3"],"0"),F(1,3),F(1,3))
        self.assertEqual(exact["minimum_out_of_band"],0)
        with self.assertRaises(ValueError):
            minimum_band_gaps(facts,4,3)
