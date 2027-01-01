import hashlib,json,unittest
from conform_cut_receipt import plan_rows,review,nearest
from fractions import Fraction
def dump(v):return json.dumps(v).encode()
class CutReceipt(unittest.TestCase):
    def test_prefix_not_each_clip(self):
        p={"target_rate":[30,1],"segments":[{"id":str(i),"frames":1,"rate":[24,1]} for i in range(4)]}
        rows,exact=plan_rows(p);self.assertEqual(exact,5)
        self.assertEqual([x["end"] for x in rows],[1,3,4,5])
        shifted=[dict(x) for x in rows];shifted[0]["end"]=2;shifted[1]["start"]=2
        r=review(dump(p),dump(shifted),hashlib.sha256(dump(p)).hexdigest())
        self.assertEqual(r["expected_end"],r["actual_end"]);self.assertFalse(r["matches"])
        self.assertEqual(r["changed_boundaries"],["0","1"])
    def test_zero_segments_not_silently_accepted(self):
        p={"target_rate":[24,1],"segments":[{"id":str(i),"frames":1,"rate":[60,1]} for i in range(4)]}
        a,_=plan_rows(p);r=review(dump(p),dump(a),hashlib.sha256(dump(p)).hexdigest())
        self.assertFalse(r["matches"]);self.assertEqual(len(r["zero_frame_segments"]),2)
    def test_exact_half_and_ntsc(self):
        self.assertEqual(nearest(Fraction(5,2)),3)
        p={"target_rate":[30000,1001],"segments":[{"id":"one","frames":4,"rate":[24000,1001]}]}
        a,t=plan_rows(p);self.assertEqual(t,5);self.assertEqual(a[0]["end"],5)
    def test_invalid_pin_duplicate(self):
        p={"target_rate":[30,1],"segments":[{"id":"a","frames":1,"rate":[24,1]}]}
        a,_=plan_rows(p)
        with self.assertRaises(ValueError):review(dump(p),dump(a),"0"*64)
        with self.assertRaises(ValueError):review(dump(p),dump(a+a),hashlib.sha256(dump(p)).hexdigest())
