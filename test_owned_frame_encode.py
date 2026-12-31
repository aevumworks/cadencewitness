import importlib.util
import unittest
from owned_frame_encode import encode,decode
from owned_frame_replay import run

@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("numpy","imageio","PIL")),"native libraries required")
class OwnedFrameTests(unittest.TestCase):
    def test_native_reuse_and_owned(self):
        r=run();self.assertEqual(len(r["rows"]),14)
        self.assertTrue(all(x["owned_match"] and x["native_count"]==3 for x in r["rows"]))
        self.assertTrue(any(not x["native_match"] for x in r["rows"]))
    def test_empty_mixed_dtype_and_coalescence(self):
        import numpy as np
        a=np.zeros((4,4,3),np.uint8)
        for stream,fmt in (([],"TIFF"),([a,a.astype(np.uint16)],"TIFF"),([a,a[:2]],"TIFF")):
            with self.assertRaises(ValueError):encode(iter(stream),fmt)
        # Distinct TIFF frames with equal pixels retain the declared count.
        self.assertEqual(len(decode(encode(iter([a,a]),"TIFF"),"TIFF")),2)
