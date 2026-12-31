import json,os,shutil,unittest
from pathlib import Path
from prores_alpha_receipt import compare
from prores_alpha_replay import fixture,replay
ROOT=Path(__file__).resolve().parent
class ProresAlphaTest(unittest.TestCase):
    def test_exact_frame_scope(self):
        raw=fixture();a=raw[3::4]
        self.assertTrue(compare(raw,a,16,16,0)["match"])
        self.assertFalse(compare(raw,None,16,16,1)["match"])
        self.assertFalse(compare(raw,a[:256],16,16,1)["match"])
        self.assertFalse(compare(raw,a+a[:256],16,16,1)["match"])
        late=a[:256]+b"\xff"*256
        self.assertEqual(compare(raw,late,16,16,1)["different_frames"],[1])
    def check_capture(self,capture):
        r={(x["case"],x["tolerance"]):x["receipt"] for x in capture["cases"]}
        self.assertEqual(r["without_alpha",1]["reason"],"alpha_plane_absent")
        self.assertTrue(r["alpha8",1]["match"])
        self.assertTrue(r["alpha16",1]["match"])
        self.assertEqual(r["late_changed",1]["different_frames"],[1])
        self.assertFalse(r["late_changed",1]["match"])
    def test_captured_native(self):
        r=json.loads((ROOT/"prores-alpha-observed.json").read_text());self.check_capture(r)
        self.assertEqual([x["receipt"]["match"] for x in r["cases"]],[False,False,False,True,False,True,False,False])
    @unittest.skipUnless(os.environ.get("PRORES_ALPHA_NATIVE")=="1" and shutil.which("ffmpeg") and shutil.which("ffprobe"),"native opt-in")
    def test_native(self):
        self.check_capture(replay())
