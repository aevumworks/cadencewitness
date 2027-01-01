import hashlib
import json
from pathlib import Path
import unittest
from seek_policy_receipt import select,review

HERE=Path(__file__).resolve().parent

class SeekPolicyTests(unittest.TestCase):
    def test_rational_boundaries(self):
        labels=[10,11,12]
        fps=[24000,1001]
        self.assertEqual(select(labels,fps,[1001,24000],"presentation")["label"],11)
        self.assertEqual(select(labels,fps,[1001,24000],"first-at-or-after")["label"],11)
        half=[1001,48000]
        self.assertEqual(select(labels,fps,half,"presentation")["timestamp"],[0,1])
        self.assertEqual(select(labels,fps,half,"first-at-or-after")["timestamp"],[1001,24000])
        self.assertEqual(select(labels,fps,[5005,48000],"presentation")["label"],12)
        self.assertEqual(select(labels,fps,[5005,48000],"first-at-or-after"),{"status":"no_frame"})

    def test_absent_differs_from_missing(self):
        p={"fps":[10,1],"labels":[1],"policy":"first-at-or-after","requests":{"a":[1,20]}}
        self.assertTrue(review(p,{"a":{"status":"no_frame"}})["matched"])
        self.assertEqual(review(p,{})["unavailable"],["a"])
        self.assertEqual(review(p,{"a":{"status":"unavailable"}})["unavailable"],["a"])

    def test_native(self):
        x=json.loads((HERE/"seek-policy-observed.json").read_bytes())
        for row in x["results"].values():
            for record in row.values():
                self.assertTrue(review(x["plan"],record["ordinary_seek"])["matched"])
                self.assertEqual(len(review(x["presentation_plan"],record["ordinary_seek"])["wrong"]),8)
                self.assertTrue(review(x["presentation_plan"],record["snapped_seek"])["matched"])

    def test_example(self):
        d=HERE/"examples/seek-policy";raw=(d/"presentation.json").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),"835433fdde4a893df3f0f2aaa58b54b372dbd797a0ae1c510703fdf1916af7fa")
        p=json.loads(raw)
        self.assertFalse(review(p,json.loads((d/"ordinary.json").read_bytes()))["matched"])
        self.assertTrue(review(p,json.loads((d/"snapped.json").read_bytes()))["matched"])
