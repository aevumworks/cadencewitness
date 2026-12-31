import random,unittest
from prores_alpha_receipt import compare
class AlphaBlockTests(unittest.TestCase):
    def test_block_boundaries_and_tolerances(self):
        rng=random.Random(71)
        for n in (1,65535,65536,65537,131073):
            a=rng.randbytes(n);raw=bytearray(n*4);raw[3::4]=a
            b=bytearray(a)
            for i in (0,n//2,n-1):b[i]=(b[i]+2)%256
            for tol in (0,1):
                delta=[abs(x-y) for x,y in zip(a,b)]
                result=compare(bytes(raw),bytes(b),n,1,tol)
                self.assertEqual(result["rows"],[{"frame":0,"mismatched_pixels":sum(x>tol for x in delta),"max_error":max(delta)}])
    def test_4k_frame_sparse_difference(self):
        w,h=3840,2160;n=w*h
        raw=bytes((20,40,60,128))*n
        a=bytearray(b"\x80"*n);a[65536]=129;a[-1]=130
        r=compare(raw,bytes(a),w,h,1)
        self.assertEqual(r["rows"],[{"frame":0,"mismatched_pixels":1,"max_error":2}])
        self.assertEqual(r["different_frames"],[0])
