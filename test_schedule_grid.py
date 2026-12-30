from fractions import Fraction as F
import unittest

from schedule_grid import compare


class GridTest(unittest.TestCase):
    def test_mean_is_not_a_local_cap(self):
        result = compare(60, 24, 24)
        strict, phase = result["strict"], result["phase"]
        self.assertEqual(strict["ticks"], list(range(0, 73, 3)))
        self.assertEqual(phase["ticks"][:5], [0, 3, 5, 8, 10])
        self.assertEqual(phase["ticks"][-1], 60)
        self.assertEqual((strict["mean_hz"], phase["mean_hz"]), ("20", "24"))
        self.assertEqual((strict["short_gaps"], phase["short_gaps"]), (0, 12))
        self.assertEqual((strict["min_gap_ms"], phase["min_gap_ms"]), ("50", "100/3"))
        self.assertEqual((strict["endpoint_error_ms"], phase["endpoint_error_ms"]),
                         ("200", "0"))

    def test_exact_divisor_and_native(self):
        for cap in ("30000/1001", "60000/1001"):
            result = compare("60000/1001", cap, 17)
            self.assertEqual(result["phase"], result["strict"])
            self.assertEqual(result["phase"]["endpoint_error_ms"], "0")
            self.assertEqual(result["phase"]["short_gaps"], 0)

    def test_partial_period_need_not_hit_the_mean(self):
        phase = compare("60.0", F(24), 3)["phase"]
        self.assertEqual(phase["mean_hz"], "45/2")
        self.assertEqual(phase["endpoint_error_ms"], "25/3")

    def test_phase_follows_ideal_and_never_repeats_a_tick(self):
        for refresh in (F(60000, 1001), F(90), F(165)):
            for cap in (F(24000, 1001), F(25), F(50)):
                result = compare(refresh, cap, 120)
                self.assertEqual(result["strict"]["short_gaps"], 0)
                ticks = result["phase"]["ticks"]
                self.assertEqual(len(ticks), 121)
                self.assertTrue(all(a < b for a, b in zip(ticks, ticks[1:])))
                for n, tick in enumerate(ticks):
                    self.assertTrue(0 <= tick - n * refresh / cap < 1)

    def test_invalid_inputs(self):
        for args in ((0, 24), (60, -1), (60, 61), (60, "1/0"), ("nan", 5),
                     (True, 1), (60.0, 20), (60, 24, 0), (60, 24, True)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                compare(*args)

    def test_integer_grid_matches_independent_fraction_oracle(self):
        from math import ceil

        for refresh in map(F, ("60", "60000/1001", "120.01", "165", "1000/3")):
            for cap in map(F, ("1/7", "23.976", "24", "25", "50", "60")):
                if cap > refresh:
                    continue
                for n in (1, 2, 3, 17, 101, 1001):
                    with self.subTest(refresh=refresh, cap=cap, intervals=n):
                        result = compare(refresh, cap, n)
                        for mode in ("strict", "phase"):
                            ratio = refresh / cap
                            ticks = [
                                j * ceil(ratio) if mode == "strict" else ceil(j * ratio)
                                for j in range(n + 1)
                            ]
                            period, tick_ms = F(1000) / cap, F(1000) / refresh
                            elapsed = ticks[-1] * tick_ms
                            gaps = [(b-a)*tick_ms for a,b in zip(ticks,ticks[1:])]
                            self.assertEqual(result[mode], {
                                "ticks": ticks,
                                "mean_hz": str(1000*n/elapsed),
                                "min_gap_ms": str(min(gaps)),
                                "short_gaps": sum(gap < period for gap in gaps),
                                "endpoint_error_ms": str(elapsed-n*period),
                            })

    def test_large_fractional_grid_retains_exact_roster(self):
        report = compare("60000/1001", "24", 100_000)
        phase = report["phase"]
        self.assertEqual(len(phase["ticks"]), 100_001)
        self.assertEqual(phase["ticks"][-1], 249_751)
        # Every gap is 2 or 3; the total uniquely determines both counts.
        self.assertEqual(phase["short_gaps"], 300_000 - 249_751)
        self.assertEqual(report["strict"]["short_gaps"], 0)
