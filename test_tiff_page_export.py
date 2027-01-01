import hashlib,importlib.util,io,json,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent

@unittest.skipUnless(importlib.util.find_spec('tifffile') and importlib.util.find_spec('numpy'),'optional TIFF encoder')
class ExportTests(unittest.TestCase):
    def test_array_handoff_all_shapes(self):
        import itertools,numpy as np,tifffile
        from tiff_page_receipt import frame_hash
        from tiff_page_export import encode,load_npy
        count=0
        for n,dtype,photo,strided in itertools.product((1,2,3,4,5,8),('uint8','uint16'),('minisblack','miniswhite'),(False,True)):
            stack=np.arange(n*11*26,dtype=np.uint32).reshape(n,11,26).astype(dtype)[:,:,::2]
            if not strided:stack=np.asfortranarray(stack)
            plan=dict(height=11,width=13,dtype=dtype,photometric=photo,frames=[frame_hash(x,dtype) for x in stack])
            before=stack.copy();npy=io.BytesIO();np.save(npy,stack,allow_pickle=False)
            self.assertTrue(np.array_equal(load_npy(npy.getvalue(),plan),before))
            # Both strided and Fortran source arrays, noncontiguous source views included.
            raw,r=encode(stack,plan);self.assertTrue(r['accepted']);self.assertTrue(np.array_equal(stack,before))
            with tifffile.TiffFile(io.BytesIO(raw)) as t:
                self.assertEqual(len(t.pages),n);self.assertTrue(all(p.samplesperpixel==1 for p in t.pages))
                for i,p in enumerate(t.pages):self.assertTrue(np.array_equal(p.asarray(),before[i]))
            count+=1
        self.assertEqual(count,48)

    def test_pinned_source_and_exact_length(self):
        from tiff_page_export import load_npy,encode
        folder=ROOT/'examples'/'tiff-pages'
        raw=(folder/'source.npy').read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),'5668e2e3daf650641517e2d770c4677016314764cb7ee405094e8b0a2b2ecf73')
        plan=json.loads((folder/'approved.json').read_bytes())
        array=load_npy(raw,plan);_,receipt=encode(array,plan)
        self.assertEqual(receipt['observed_pages'],3);self.assertTrue(receipt['accepted'])
        for wrong in (raw+b'0',raw[:-1]):
            with self.assertRaises(ValueError):load_npy(wrong,plan)

    def test_actual_files_no_overwrite(self):
        import numpy as np
        from tiff_page_receipt import frame_hash
        with tempfile.TemporaryDirectory(prefix='交付 TIFF ') as tmp:
            d=Path(tmp);npy=d/'source.npy';plan_path=d/'approved.json';out=d/'output.tiff'
            stack=np.arange(3*11*13,dtype=np.uint16).reshape(3,11,13)
            np.save(npy,stack,allow_pickle=False)
            plan=dict(height=11,width=13,dtype='uint16',photometric='minisblack',frames=[frame_hash(f,'uint16') for f in stack])
            plan_path.write_bytes(json.dumps(plan).encode());pin=hashlib.sha256(plan_path.read_bytes()).hexdigest()
            before=npy.read_bytes(),plan_path.read_bytes()
            cmd=[sys.executable,'-B',str(ROOT/'tiff_page_export.py'),str(npy),str(plan_path),'--require-plan-sha256',pin,'--out',str(out)]
            result=subprocess.run(cmd,capture_output=True,timeout=20);self.assertEqual(result.returncode,0,result.stderr)
            saved=out.read_bytes();self.assertEqual(json.loads(result.stdout)['file_sha256'],hashlib.sha256(saved).hexdigest())
            self.assertEqual(subprocess.run(cmd,capture_output=True,timeout=20).returncode,2)
            for field,value in [('--out',str(npy)),('--require-plan-sha256','0'*64)]:
                bad=cmd.copy();bad[bad.index(field)+1]=value;self.assertEqual(subprocess.run(bad,capture_output=True,timeout=20).returncode,2)
            self.assertEqual((npy.read_bytes(),plan_path.read_bytes()),before)
            self.assertEqual(out.read_bytes(),saved);self.assertEqual(set(d.iterdir()),{npy,plan_path,out})
            out.unlink();np.save(npy,stack[::-1],allow_pickle=False);self.assertEqual(subprocess.run(cmd,capture_output=True,timeout=20).returncode,2)
            self.assertFalse(out.exists())

if __name__=='__main__':unittest.main()
