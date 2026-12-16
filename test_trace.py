from fractions import Fraction as F
from itertools import product
import unittest

from trace import classify,envelope,shortest_conflict

class TraceTests(unittest.TestCase):
    def test_rounded_traces(self):
        first=[1000,1033,1066,1099,1132]
        second=[1000,1033,1067,1100,1133]
        bad=classify(envelope(first,".5"),"100/3")
        self.assertEqual(bad["verdict"],"violation")
        self.assertEqual(bad["certificate"],dict(start_index=0,end_index=4,
                                               available=F(133),required=F(400,3)))
        self.assertTrue(bad["pairwise_possible"])
        self.assertEqual(classify(envelope(second,".5"),"100/3")["verdict"],"ambiguous")

    def test_closed_boundary_and_inconsistent(self):
        self.assertEqual(classify([(0,1),(1,2)],2)["verdict"],"ambiguous")
        self.assertEqual(classify([(0,1),(3,4)],2)["verdict"],"compliant")
        self.assertEqual(classify([(2,3),(0,1)],0)["verdict"],"inconsistent")
        self.assertEqual(classify([(0,1),(0,1)],0)["verdict"],"compliant")
        self.assertEqual(classify([],100)["verdict"],"compliant")

    def test_shortest_conflict_against_all_pairs(self):
        windows=[(a,b) for a in range(3) for b in range(a,3)]
        for bounds in product(windows,repeat=4):
            for t in (F(0),F(1,2),F(1),F(2)):
                spans=[(i-j,j,i) for j in range(len(bounds)) for i in range(j+1,len(bounds))
                       if bounds[i][1]-bounds[j][0]<(i-j)*t]
                got=shortest_conflict(bounds,t)
                if not spans:
                    self.assertIsNone(got)
                else:
                    _,j,i=min(spans)
                    self.assertEqual((got["start_index"],got["end_index"]),(j,i))

    def test_invalid(self):
        for bounds,minimum in [([(1,0)],0), ([(0,1)],-1), ([(.1,1)],0)]:
            with self.assertRaises(ValueError):
                classify(bounds,minimum)
