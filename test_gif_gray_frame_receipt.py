import json
import unittest
from pathlib import Path
from gif_gray_frame_receipt import review,sha
FIX=Path(__file__).parent/'examples/gif-gray-demo'

class FrameTest(unittest.TestCase):
    def setUp(self):
        self.plan=(FIX/'approved.json').read_bytes()
        self.good=(FIX/'v3.json').read_bytes()

    def test_actual_captures(self):
        self.assertTrue(review(self.plan,self.good,sha(self.plan))['matched'])
        self.assertEqual(review(self.plan,(FIX/'legacy.json').read_bytes(),sha(self.plan))['changed_ordinals'],[0,1])
        self.assertEqual(json.loads(self.plan)['source_sha256'],sha((FIX/'source.gif').read_bytes()))

    def test_frame_order_and_missing(self):
        r=json.loads(self.good);r['frames'].reverse()
        self.assertEqual(review(self.plan,json.dumps(r).encode(),sha(self.plan))['changed_ordinals'],[0,1])
        r['frames'].pop()
        self.assertEqual(review(self.plan,json.dumps(r).encode(),sha(self.plan))['changed_ordinals'],[0,1])

    def test_pin_and_source(self):
        with self.assertRaises(ValueError):review(self.plan,self.good,'0'*64)
        r=json.loads(self.good);r['source_sha256']='0'*64
        with self.assertRaises(ValueError):review(self.plan,json.dumps(r).encode(),sha(self.plan))
