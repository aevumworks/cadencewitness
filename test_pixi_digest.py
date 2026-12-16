"""Contract tests for replay evidence; no Node or Pixi checkout needed."""
from collections import Counter
import unittest

from analyze_pixi import ordered_trace_digest, summarize


class OrderedTraceDigestTests(unittest.TestCase):
    SAME_HISTOGRAM_A = ([60, 62, 65], [2000, 2033, 2083])
    SAME_HISTOGRAM_B = ([60, 63, 65], [2000, 2050, 2083])

    def test_canonical_ascii_includes_header_and_final_lf(self):
        self.assertEqual(
            ordered_trace_digest(*self.SAME_HISTOGRAM_A),
            "92776d177c5ed46f7de03a96ab48a3f2f7117a3273acbd5aa4fa1da18ae48533",
        )

    def test_same_counts_and_histograms_do_not_imply_same_digest(self):
        def hist(series):
            return Counter(b - a for a, b in zip(series, series[1:]))

        first = self.SAME_HISTOGRAM_A
        second = self.SAME_HISTOGRAM_B
        self.assertEqual(tuple(map(hist, first)), tuple(map(hist, second)))
        self.assertNotEqual(ordered_trace_digest(*first), ordered_trace_digest(*second))

    def test_analyzer_verifies_digest_and_still_reads_older_raw_files(self):
        frames, rounded = self.SAME_HISTOGRAM_A
        run = dict(frames=frames, rounded_ms=rounded, callbacks=len(frames),
                   max_fps=30, synthetic_hz=60)
        report = summarize(run)
        self.assertNotIn("frames", report)
        self.assertNotIn("rounded_ms", report)
        digest = ordered_trace_digest(frames, rounded)
        self.assertEqual(report["ordered_trace_sha256"], digest)
        self.assertEqual(summarize(dict(run, ordered_trace_sha256=digest)), report)
        # Swap in a different valid ordered series with the same histograms.
        frames, rounded = self.SAME_HISTOGRAM_B
        with self.assertRaisesRegex(ValueError, "SHA-256 does not match"):
            summarize(dict(run, frames=frames, rounded_ms=rounded,
                           ordered_trace_sha256=digest))

    def test_digest_rejects_invalid_encoding_inputs(self):
        with self.assertRaisesRegex(ValueError, "inconsistent replay lengths"):
            ordered_trace_digest([1, 2], [1000])
        for invalid in (1.0, True, "1"):
            with self.subTest(invalid=invalid):
                with self.assertRaisesRegex(ValueError, "integer frames"):
                    ordered_trace_digest([invalid], [1000])
