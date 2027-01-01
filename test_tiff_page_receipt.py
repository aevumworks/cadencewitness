import hashlib,importlib.util,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from tiff_page_receipt import validate
ROOT=Path(__file__).resolve().parent

class PageTests(unittest.TestCase):
    def test_plan_bounds(self):
        good={'height':11,'width':13,'dtype':'uint16','photometric':'minisblack','frames':['0'*64]*3}
        validate(good)
        for updates in ({'height':0},{'width':True},{'dtype':'object'},{'photometric':'rgb'},{'frames':[]},{'height':8192,'width':8192},{'frames':['no']}):
            with self.assertRaises(ValueError):validate({**good,**updates})

    def test_capture_counts(self):
        for key,pin in [('2374','245c4545e00c29d0730a56a3679667ad07c3b968b03cee5f5622cff163fd10bf'),('2390','ff22416138fb9c83a1f85f4e4c13b39b810e5056fde83e5684ac435883f55b2e')]:
            raw=(ROOT/f'tiff-pages-{key}-observed.json').read_bytes();self.assertEqual(hashlib.sha256(raw).hexdigest(),pin)
            rows=json.loads(raw)['rows'];self.assertEqual(len(rows),96)
            self.assertTrue(all(r['logical_match'] for r in rows))
            failures=[r for r in rows if not r['receipt']]
            self.assertEqual(len(failures),16);self.assertTrue(all(r['producer']=='imageio' and r['pages']==1 and r['pillow_pages'] in (1,None) and r['n'] in (3,4) for r in failures));self.assertEqual(sum(r["pillow_pages"] is None for r in failures),6)

    @unittest.skipUnless(importlib.util.find_spec('tifffile') and importlib.util.find_spec('numpy'),'optional TIFF decoder')
    def test_actual_tiff_cli(self):
        import numpy as np,tifffile
        from tiff_page_receipt import frame_hash, review
        examples=ROOT/'examples'/'tiff-pages'
        plan_bytes=(examples/'approved.json').read_bytes()
        self.assertEqual(hashlib.sha256(plan_bytes).hexdigest(),'4beaa3c66ef43edb319c202a9af69c7026511727fd081e8b128b0929b9e80cc5')
        approved=json.loads(plan_bytes)
        for name,pages in [('imageio.tiff',1),('tifffile.tiff',3)]:
            report=review((examples/name).read_bytes(),approved)
            self.assertEqual(report['observed_pages'],pages);self.assertEqual(report['accepted'],pages==3)
        with tempfile.TemporaryDirectory(prefix='分帧 TIFF ') as td:
            folder=Path(td);plan_path=folder/'approved.json';path=folder/'output.tiff'
            stack=np.arange(3*11*13,dtype=np.uint16).reshape(3,11,13)
            plan={'height':11,'width':13,'dtype':'uint16','photometric':'minisblack','frames':[frame_hash(a,'uint16') for a in stack]}
            plan_path.write_bytes(json.dumps(plan).encode());pin=hashlib.sha256(plan_path.read_bytes()).hexdigest()
            controls=[(stack,'minisblack',None,0),(stack,'minisblack','separate',1),(stack[::-1],'minisblack',None,1),(stack,'miniswhite',None,1),(stack[:2],'minisblack',None,1)]
            for data,photo,planar,status in controls:
                tifffile.imwrite(path,data,photometric=photo,planarconfig=planar)
                before=path.read_bytes(),plan_path.read_bytes()
                result=subprocess.run([sys.executable,'-B',str(ROOT/'tiff_page_receipt.py'),str(plan_path),str(path),'--require-plan-sha256',pin],capture_output=True,timeout=15)
                self.assertEqual(result.returncode,status,result.stderr);self.assertEqual((path.read_bytes(),plan_path.read_bytes()),before)
                report=json.loads(result.stdout);self.assertEqual(report['accepted'],status==0)
                if planar=='separate':
                    self.assertEqual(report['observed_pages'],1);self.assertTrue(np.array_equal(tifffile.imread(path),stack))
            bad=subprocess.run([sys.executable,'-B',str(ROOT/'tiff_page_receipt.py'),str(plan_path),str(path),'--require-plan-sha256','0'*64],capture_output=True,timeout=15)
            self.assertEqual(bad.returncode,2)

if __name__=='__main__':unittest.main()
