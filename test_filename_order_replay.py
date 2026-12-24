import shutil
import unittest
from filename_order_replay import replay


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg tools not installed')
class FilenameOrderReplayTests(unittest.TestCase):
    def test_actual_lossless_sequence(self):
        r=replay();self.assertEqual(r['timeline_receipt']['reference_frames'],12)
        self.assertEqual(r['timeline_receipt']['candidate_frames'],12)
        self.assertTrue(r['timeline_receipt']['same_exact_pts'])
        self.assertFalse(r['timeline_receipt']['same_decoded_frame_sequence'])
        self.assertTrue(r['same_frame_hash_multiset'])
        self.assertEqual(r['different_frame_positions'],11)
        self.assertIsNone(r['timeline_receipt']['offset_runs'])
        self.assertTrue(r['control_matches'])
