import unittest
from subtitle_timeline_receipt import review

class TimelineTests(unittest.TestCase):
    def test_raw_order_and_nonpositive(self):
        raw=b"1\n00:00:00,000 --> 00:00:00,400\nA\n\n2\n00:00:00,400 --> 00:00:00,320\nB\n\n3\n00:00:00,320 --> 00:00:00,800\nC\n\n4\n00:00:00,800 --> 00:00:00,800\nD\n"
        r=review(raw,"srt");self.assertFalse(r["matched"])
        self.assertEqual(r["backwards"],[2]);self.assertEqual(r["zero_duration"],[4])
        self.assertEqual(r["regressed_start"],[3]);self.assertEqual(r["overlap_with_prior"],[3])
    def test_valid_overlap_is_diagnostic(self):
        r=review(b"WEBVTT\r\n\r\ncue1\r\n00:00.000 --> 00:01.000\r\nA\r\n\r\n00:00.500 --> 00:01.100\r\nB\r\n","vtt")
        self.assertTrue(r["matched"]);self.assertEqual(r["overlap_with_prior"],[2])
    def test_unsupported(self):
        for raw in (b"WEBVTT\n\nSTYLE\n::cue{}",b"WEBVTT\n\n00:00.000 --> 00:01.000 align:start\nA",b"\xff"):
            with self.assertRaises(ValueError): review(raw,"vtt")
