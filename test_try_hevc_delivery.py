import json,shutil,subprocess,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent

@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"native tools required")
class HEVCQuickstartTests(unittest.TestCase):
    def test_native_cli_trial(self):
        p=subprocess.run([sys.executable,"-S","-B",str(ROOT/"try_hevc_delivery.py")],capture_output=True,timeout=90)
        self.assertEqual(p.returncode,0,p.stderr)
        r=json.loads(p.stdout)
        self.assertEqual(r["batch_exits"],[0,1,2])
        self.assertEqual(r["cases_by_status"],{"matches":["correct"],"differs":["changed-sps","wrong-placement"],"unverified":["missing"]})
        self.assertTrue(r["originals_preserved"])
