"""Small closed boxes: compare against integer-grid enumeration, not propagation.

Why a finite grid is complete here: after translation and scaling, all endpoints
and the requested gap g are integers. Rounding every timestamp t down preserves
nondecreasing order, bounds and any gaps >= g. To preserve a specific gap < g
starting at x, round every t to floor(t + ceil(x) - x). This common rounding
still preserves bounds and order, and the selected gap is now <= g - 1.
Thus both kinds of continuous witnesses, if possible, exist on this grid.
"""
from fractions import Fraction as F
from itertools import combinations_with_replacement, product
import unittest

from trace import classify


def enumerate_grid(boxes, gap):
    choices = (range(lo, hi + 1) for lo, hi in boxes)
    outcomes = set()
    for trace in product(*choices):
        gaps = [b - a for a, b in zip(trace, trace[1:])]
        if all(step >= 0 for step in gaps):
            outcomes.add(all(step >= gap for step in gaps))
    if not outcomes:
        return "inconsistent"
    if len(outcomes) == 2:
        return "ambiguous"
    return "compliant" if True in outcomes else "violation"


class TraceOracleTest(unittest.TestCase):
    def check_witness(self, witness, bounds):
        self.assertEqual(len(witness), len(bounds))
        self.assertTrue(all(lo <= t <= hi for t, (lo, hi) in zip(witness, bounds)))
        gaps = [b - a for a, b in zip(witness, witness[1:])]
        self.assertTrue(all(g >= 0 for g in gaps))
        return gaps

    def check_result(self, result, bounds, gap, expected):
        self.assertEqual(result["verdict"], expected, (bounds, gap, result))
        if expected in ("inconsistent", "violation"):
            certificate = result["certificate"]
            i, j = certificate["start_index"], certificate["end_index"]
            self.assertTrue(0 <= i < j < len(bounds))
            available = bounds[j][1] - bounds[i][0]
            required = 0 if expected == "inconsistent" else (j - i) * gap
            self.assertEqual(certificate["available"], available)
            self.assertEqual(certificate["required"], required)
            self.assertLess(available, required)
            return

        gaps = self.check_witness(result["compliant_witness"], bounds)
        self.assertTrue(all(g >= gap for g in gaps))
        if expected == "ambiguous":
            gaps = self.check_witness(result["violating_witness"], bounds)
            i = result["short_gap_index"]
            self.assertTrue(0 <= i < len(gaps))
            self.assertLess(gaps[i], gap)

    def test_exhaustive_small_boxes(self):
        seen = set()
        checked = 0
        for size, k, offset, unit in ((3, 4, 0, F(1)), (4, 3, 10**18, F(1, 3))):
            boxes = list(combinations_with_replacement(range(k), 2))
            for seq in product(boxes, repeat=size):
                bounds = [(offset + a * unit, offset + b * unit) for a, b in seq]
                for g in (0, 1, 2):
                    verdict = enumerate_grid(seq, g)
                    seen.add(verdict)
                    self.check_result(classify(bounds, g * unit), bounds, g * unit, verdict)
                    checked += 1
        self.assertEqual(checked, 6888)
        self.assertEqual(seen, {"inconsistent", "violation", "ambiguous", "compliant"})

    def test_shortest_counterexample_to_neighbor_feasibility(self):
        # Each pair fits separately, but one timestamp cannot be both 0 and 1.
        bounds = [(0, 0), (0, 1), (1, 1)]
        self.assertTrue(all(enumerate_grid(bounds[i:i + 2], 1) == "ambiguous"
                            for i in (0, 1)))
        result = classify(bounds, 1)
        self.check_result(result, bounds, 1, "violation")
        self.assertTrue(result["pairwise_possible"])
