from fractions import Fraction as F
from itertools import product
import json
import subprocess
import sys
from pathlib import Path
import unittest

from trace import classify, envelope, sensitivity


class SensitivityTest(unittest.TestCase):
    def test_reverse_input_has_two_separate_thresholds(self):
        self.assertEqual(sensitivity([3, 1, 5], 3), {
            "consistent_from_ms": F(1), "compliant_possible_from_ms": F(5, 2),
            "compliant_guarantee": {"kind": "none"},
            "ordering_span": (0, 1), "required_span": (0, 1),
        })

    def test_boundary_matches_original_classifier(self):
        for count in range(5):
            for times in product(range(4), repeat=count):
                for gap in (F(0), F(1), F(5, 3)):
                    r = sensitivity(times, gap)
                    for d in (F(0), F(1, 2), F(1), F(2), F(4)):
                        g = r["compliant_guarantee"]
                        if d < r["consistent_from_ms"]:
                            want = "inconsistent"
                        elif d < r["compliant_possible_from_ms"]:
                            want = "violation"
                        elif g["kind"] == "all_consistent" or (
                                g["kind"] == "bounded" and d <= g["through_ms"]):
                            want = "compliant"
                        else:
                            want = "ambiguous"
                        self.assertEqual(classify(envelope(times, d), gap)["verdict"],
                                         want, (times, gap, d))

    def test_cli_modes(self):
        script = Path(__file__).with_name("trace.py")
        opts = [sys.executable, str(script), "--min-gap-ms", "100/3"]
        samples = ["1000", "1033", "1066", "1099", "1132", "1166", "1200"]
        a = json.loads(subprocess.check_output(opts + ["--sensitivity"] + samples))
        self.assertEqual(a["compliant_possible_from_ms"], "2/3")
        b = json.loads(subprocess.check_output(opts + ["--error-ms", ".5"] + samples))
        self.assertEqual(b["verdict"], "violation")
        bad = subprocess.run(opts + ["--sensitivity", "--error-ms", ".5"] + samples,
                             capture_output=True)
        self.assertEqual(bad.returncode, 2)
