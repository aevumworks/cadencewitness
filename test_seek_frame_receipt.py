import hashlib
import json
from pathlib import Path
import unittest
from seek_frame_receipt import review

HERE=Path(__file__).resolve().parent

class SeekFrameTests(unittest.TestCase):
    def test_actual_capture(self):
        x=json.loads((HERE/"seek-frame-observed.json").read_bytes())
        for row in x["results"].values():
            self.assertEqual(row["sequence"],x["expected_sequence"])
            for obs in row["observations"].values():
                self.assertTrue(review(x["plan"],obs)["matched"])

    def test_stale_and_unavailable(self):
        d=HERE/"examples/seek-frame"
        raw=(d/"plan.json").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),"2485e544a1a942404c860db7094bbd17982e80777a35afd78d4d94be82948777")
        plan=json.loads(raw)
        observed=json.loads((d/"input.json").read_bytes())
        observed["1"]=observed["0"]
        observed["2"]=None
        del observed["3"]
        r=review(plan,observed)
        self.assertFalse(r["matched"])
        self.assertEqual(r["wrong"],["1"])
        self.assertEqual(r["unavailable"],["2","3"])

    def test_extra(self):
        r=review({"a":{"request_tenths":0,"expected_frame":1}},{"a":True,"b":1})
        self.assertEqual(r["wrong"],["a"])
        self.assertEqual(r["unexpected"],["b"])
