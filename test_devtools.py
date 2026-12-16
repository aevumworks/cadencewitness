import gzip
from hashlib import sha256
from itertools import product
import json
import unittest
from unittest.mock import patch

import analyze_devtools as dut
from trace import minimum_long_gaps


class DevToolsTests(unittest.TestCase):
    def test_separated_count_spectrum_against_point_enumeration(self):
        choices = [tuple((3*i+a,3*i+b) for a in range(3) for b in range(a,3))
                   for i in range(4)]
        for windows in product(*choices):
            traces = list(product(*(range(lo,hi+1) for lo,hi in windows)))
            for cap in range(7):
                want = sorted({sum(b-a>cap for a,b in zip(xs,xs[1:]))
                               for xs in traces})
                self.assertEqual(dut.attainable_counts(windows,cap),want)
        self.assertEqual(dut.attainable_counts([(0,0),(50050,50050),(100101,100101)],50050),[1])
        with self.assertRaises(ValueError):
            dut.attainable_counts([(0,1),(1,2)],1)

    def test_boundary_and_global_only_certificate(self):
        half = [(0,0),(9500,10499),(60500,61499),(111500,112499)]
        closed = [(0,0),(9500,10500),(60500,61500),(111500,112500)]
        self.assertEqual(minimum_long_gaps(half,50050)["minimum_long_gaps"],1)
        self.assertEqual(minimum_long_gaps(half,50000)["minimum_long_gaps"],2)
        self.assertEqual(minimum_long_gaps(closed,50000)["minimum_long_gaps"],1)
        self.assertEqual(sum(b[0]-a[1]>50050 for a,b in zip(half,half[1:])),0)

    def test_hash_before_decompression(self):
        with self.assertRaisesRegex(ValueError,"compressed trace"):
            dut.read_offsets(b"not gzip")

    def test_event_linkage_and_secondary_hash(self):
        def event(name,ph,ts,data,duration=None):
            e=dict(name=name,ph=ph,pid=3601132,tid=1,ts=ts,
                   args={"data":{"frame":dut.FRAME,**data}})
            if duration is not None:
                e["dur"]=duration
            return e
        base = [e for i in range(63) for e in (
            event("FireAnimationFrame","X",10*i,{"id":262+i},6),
            event("FunctionCall","X",10*i+1,{"url":dut.CLOTH_URL,"functionName":"animate","lineNumber":610},4),
            event("RequestAnimationFrame","I",10*i+3,{"id":263+i,"stackTrace":[
                {"url":dut.CLOTH_URL,"functionName":"animate","lineNumber":612}]}))]
        good = list(range(0,630,10))

        def read(events):
            data=gzip.compress(json.dumps(events).encode())
            with patch.object(dut,"TRACE_SHA",sha256(data).hexdigest()), patch.object(dut,"OFFSET_SHA",dut.offsets_digest(good)):
                return dut.read_offsets(data)

        self.assertEqual(read(base[::-1]),good)
        with self.assertRaisesRegex(ValueError,"unexpected event counts"):
            read(base[:-1])
        changed=json.loads(json.dumps(base))
        changed[5]["args"]["data"]["id"]=0
        with self.assertRaisesRegex(ValueError,"linkage"):
            read(changed)
        changed=json.loads(json.dumps(base))
        changed[4]["ts"]+=1
        changed[4]["dur"]-=1
        with self.assertRaisesRegex(ValueError,"callback offsets"):
            read(changed)
