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
