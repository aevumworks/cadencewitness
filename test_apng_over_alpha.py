import json
from pathlib import Path
import unittest
from apng_over_alpha_replay import fixture
from apng_playback_receipt import structure


class APNGOverAlpha(unittest.TestCase):
    def test_recorded_cases_and_fixture(self):
        for snapshot in ("apng-over-alpha-observed.json","apng-over-alpha-702-observed.json"):
            self.check_snapshot(snapshot)

    def check_snapshot(self,snapshot):
        r=json.loads(Path(__file__).with_name(snapshot).read_bytes())
        cases=r["cases"]
        self.assertEqual(len(cases),12)
        for c in cases:
            raw=fixture(c["bg"],c["overlay_alpha"],c["blend"])
            self.assertEqual(structure(raw)["played_frame_count"],2)
            expected=[[c["bg"]]*2,[c["bg"],255 if c["bg"]==255 and c["blend"] else c["overlay_alpha"]]]
            self.assertEqual(c["expected_alpha"],expected)
            self.assertEqual(c["ffmpeg_alpha"],expected)
            self.assertEqual(c["pillow_alpha"]==expected,c["blend"]==0)
