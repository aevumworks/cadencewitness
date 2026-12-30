import unittest,struct,json,tempfile,sys,subprocess
from pathlib import Path
from flat_alpha_receipt import review,pin
class Tests(unittest.TestCase):
    def setup_data(self,mask=None,**kwargs):
        if mask is None:mask=struct.pack("<2f",0.25,0.75)
        p={"frame":[4,2],"mask":[2,1],"offset":[1,0],"foreground":[240,100,40],"background":[200,200,200],"mask_sha256":pin(mask),"tolerance":1}
        p.update(kwargs);raw=json.dumps(p).encode();return raw,mask
    def test_approved_placement_and_color(self):
        p,m=self.setup_data();data=bytes([200,200,200,210,175,160,230,125,80,200,200,200]+[200,200,200]*4)
        r=review(p,pin(p),m,data);self.assertTrue(r["matched"])
        bad=bytearray(data);bad[3]=0
        r=review(p,pin(p),m,bytes(bad));self.assertFalse(r["matched"]);self.assertEqual(r["different_pixels"],1);self.assertEqual(r["out_of_convex_bounds_pixels"],1)
        wrong=bytearray(data);wrong[3]=230
        r=review(p,pin(p),m,bytes(wrong));self.assertFalse(r["matched"]);self.assertEqual(r["out_of_convex_bounds_pixels"],0)
        with self.assertRaises(ValueError):review(p,"0"*64,m,data)
        with self.assertRaises(ValueError):review(p,pin(p),struct.pack("<2f",0,1),data)
        with self.assertRaises(ValueError):review(p,pin(p),m,data[:-1])
    def test_invalid_mask_and_plan(self):
        for v in (-0.1,1.1,float("nan"),float("inf")):
            p,m=self.setup_data(struct.pack("<2f",v,1))
            with self.assertRaises(ValueError):review(p,pin(p),m,bytes(24))
        for edits in ({"offset":[-1,0]},{"offset":[3,0]},{"frame":[2,0]},{"tolerance":2},{"foreground":[1,2,300]}):
            p,m=self.setup_data(**edits)
            with self.assertRaises(ValueError):review(p,pin(p),m,bytes(24))
    def test_cli_read_only(self):
        p,m=self.setup_data();good=bytes([200,200,200,210,175,160,230,125,80,200,200,200]+[200,200,200]*4)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);plan=root/"plan.json";mask=root/"mask.f32";frame=root/"frame.rgb"
            plan.write_bytes(p);mask.write_bytes(m)
            for value,code in ((good,0),(bytes(24),1),(b"bad",2)):
                frame.write_bytes(value)
                r=subprocess.run([sys.executable,str(Path(__file__).with_name("flat_alpha_receipt.py")),str(plan),str(mask),str(frame),"--require-approved-sha256",pin(p)],capture_output=True,text=True)
                self.assertEqual(r.returncode,code,r.stderr)
                self.assertEqual((plan.read_bytes(),mask.read_bytes(),frame.read_bytes()),(p,m,value))
if __name__=="__main__":unittest.main()
