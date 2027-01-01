import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from frame_rate_metadata_receipt import rate,review

class FrameRateMetadataTests(unittest.TestCase):
    def setUp(self):
        self.probe={'streams':[{'index':0,'codec_type':'video','avg_frame_rate':'30000/1001','nb_read_frames':'240'}]}
    def test_rational(self):
        r=review('30000 1001',self.probe,0)
        self.assertEqual(r['status'],'match')
        self.assertEqual(r['declared_rate'],'30000/1001')
        self.assertEqual(r['decoded_frames'],240)
    def test_mismatch_and_finite(self):
        for value in ['300001001','29.97']:
            self.assertEqual(review(value,self.probe,0)['status'],'mismatch')
        for value in ['0','50 0','nan','foo','30000 1001 1']:
            self.assertEqual(review(value,self.probe,0)['status'],'invalid_declaration')
    def test_require_independent_count(self):
        del self.probe['streams'][0]['nb_read_frames']
        with self.assertRaises(ValueError):review('30000 1001',self.probe,0)
    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'probe.json';raw=json.dumps(self.probe).encode();f.write_bytes(raw)
            cmd=[sys.executable,'-S','-B',str(Path(__file__).with_name('frame_rate_metadata_receipt.py')),str(f),'--stream-index','0','--declared-rate','300001001']
            p=subprocess.run(cmd,capture_output=True)
            self.assertEqual(p.returncode,1)
            self.assertEqual(json.loads(p.stdout)['decoded_frames'],240)
            self.assertEqual(f.read_bytes(),raw)
