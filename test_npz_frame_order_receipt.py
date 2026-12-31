import importlib.util
from io import BytesIO
import unittest
from npz_frame_order_receipt import digest,review
from npz_frame_order_replay import run

@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("numpy","imageio")),"native imageio required")
class NPZTests(unittest.TestCase):
    def test_native_order(self):
        r=run();self.assertEqual(len(r["rows"]),21)
        self.assertEqual(sum(x["match"] for x in r["rows"]),9)
    def test_wrong_source_and_roster(self):
        import numpy as np
        source=[np.zeros((3,4),np.uint8),np.ones((3,4),np.uint8)]
        plan={"frames":[digest(x) for x in source]}
        f=BytesIO();np.savez(f,*source[::-1])
        result=review(f.getvalue(),plan)
        self.assertEqual(result["source_wrong_positions"],[0,1]);self.assertFalse(result["reader_checked"])
        f=BytesIO();np.savez(f,arr_0=source[0],arr_02=source[1])
        with self.assertRaises(ValueError):review(f.getvalue(),plan)
    def test_cli_pin_and_frame_order(self):
        import hashlib,json,subprocess,sys
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import numpy as np
        with TemporaryDirectory() as d:
            f=Path(d)/"frames.npz";p=Path(d)/"approved.json"
            for n,code in ((4,0),(12,1)):
                frames=[np.full((4,5),i,np.uint8) for i in range(n)]
                np.savez(f,*frames)
                raw=json.dumps({"frames":[digest(a) for a in frames]}).encode();p.write_bytes(raw);before=f.read_bytes()
                cmd=[sys.executable,"-B","npz_frame_order_receipt.py",str(f),str(p),"--plan-sha256"]
                r=subprocess.run(cmd+[hashlib.sha256(raw).hexdigest()],capture_output=True)
                self.assertEqual(r.returncode,code,r.stderr)
                self.assertEqual(subprocess.run(cmd+["0"*64],capture_output=True).returncode,2)
                self.assertEqual(f.read_bytes(),before);self.assertEqual(p.read_bytes(),raw)
