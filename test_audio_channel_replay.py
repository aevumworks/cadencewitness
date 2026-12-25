import shutil
import unittest

from audio_channel_replay import replay


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class AudioChannelReplayTest(unittest.TestCase):
    def test_ordered_and_mono_fingerprints(self):
        rows = replay()
        reference, swapped, duplicated = (rows[key] for key in
                                           ("reference", "swap", "duplicate_left"))
        for row in rows.values():
            self.assertEqual(row["stream"], reference["stream"])
            self.assertEqual(row["samples_per_channel"], 48000)
        self.assertEqual(reference["first_nonzero_sample"], [4800, 24000])
        self.assertEqual(swapped["first_nonzero_sample"], [24000, 4800])
        self.assertEqual(duplicated["first_nonzero_sample"], [4800, 4800])
        self.assertEqual(reference["mono_sha256"], swapped["mono_sha256"])
        self.assertNotEqual(reference["mono_sha256"], duplicated["mono_sha256"])
        self.assertNotEqual(reference["stereo_sha256"], swapped["stereo_sha256"])
        self.assertEqual(reference["ordered_channel_sha256"],
                         list(reversed(swapped["ordered_channel_sha256"])))
        self.assertNotEqual(reference["ordered_channel_sha256"],
                            duplicated["ordered_channel_sha256"])
