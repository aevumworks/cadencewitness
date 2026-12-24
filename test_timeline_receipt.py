from fractions import Fraction
import unittest

from timeline_receipt import compare


class TimelineReceiptTests(unittest.TestCase):
    def test_middle_segment_shift_with_matching_endpoints(self):
        p = [Fraction(i * 100, 3) for i in range(180)]
        q = [x + (Fraction(50, 3) if 60 <= i < 120 else 0) for i, x in enumerate(p)]
        keys = [(1, str(i)) for i in range(180)]
        self.assertEqual(p[0], q[0])
        self.assertEqual(p[-1], q[-1])
        r = compare((p, keys), (q, keys))
        self.assertTrue(r["same_decoded_frame_sequence"])
        self.assertFalse(r["matched"])
        self.assertEqual(r["shifted_frames"], 60)
        self.assertEqual(r["offset_runs"], [
            {"first_frame": 60, "last_frame": 119, "frames": 60,
             "candidate_minus_reference_ms": "50/3"}
        ])

    def test_exact_match(self):
        item = ([Fraction(0), Fraction(100, 3)], [(1, "a"), (1, "b")])
        r = compare(item, item)
        self.assertTrue(r["matched"])
        self.assertEqual(r["shifted_frames"], 0)

    def test_refuse_content_alignment_after_reorder_or_deletion(self):
        p = [Fraction(0), Fraction(1)]
        keys = [(1, "a"), (1, "b")]
        for q, other in ((p, keys[::-1]), (p[:1], keys[:1])):
            r = compare((p, keys), (q, other))
            self.assertFalse(r["same_decoded_frame_sequence"])
            self.assertIsNone(r["offset_runs"])

    def test_split_offset_runs_and_negative(self):
        p = [Fraction(i) for i in range(5)]
        q = [Fraction(0), Fraction(1, 2), Fraction(2), Fraction(5, 2), Fraction(4)]
        keys = [(1, "a")] * 5
        self.assertEqual(compare((p, keys), (q, keys))["offset_runs"], [
            {"first_frame": 1, "last_frame": 1, "frames": 1,
             "candidate_minus_reference_ms": "-1/2"},
            {"first_frame": 3, "last_frame": 3, "frames": 1,
             "candidate_minus_reference_ms": "-1/2"},
        ])

    def test_mismatch_between_input_hash_and_pts_count(self):
        with self.assertRaises(ValueError):
            compare(([Fraction(0)], []), ([Fraction(0)], [(1, "a")]))
