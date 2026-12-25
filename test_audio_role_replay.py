import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                     "requires FFmpeg and ffprobe")
class AudioRoleReplayTests(unittest.TestCase):
    def test_actual_remux_and_automatic_selection(self):
        script = Path(__file__).with_name("audio_role_replay.py")
        rows = [json.loads(line) for line in subprocess.check_output(
            [sys.executable, str(script)], text=True, timeout=60).splitlines()]
        self.assertEqual([r["receipt"] for r in rows],
                         ["matches", "matches", "differs", "differs", "unverified"])
        self.assertEqual(rows[1]["matched_ordinals"], [1, 0])
        self.assertEqual(rows[0]["ffmpeg_auto_selected_approved_identity"], [0])
        self.assertEqual(rows[2]["ffmpeg_auto_selected_approved_identity"], [1])


if __name__ == "__main__":
    unittest.main()
