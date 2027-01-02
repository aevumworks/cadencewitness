import hashlib
from pathlib import Path
import random
import tempfile
import unittest

from subtitle_overlap_receipt import parse,project,render,review,stage


class SubtitleOverlap(unittest.TestCase):
    def test_exact_intervals(self):
        source=[(100,2100,("A",)),(1100,3100,("B",)),(3100,4100,("C",))]
        want=[(100,1100,("A",)),(1100,2100,("A","B")),(2100,3100,("B",)),(3100,4100,("C",))]
        self.assertEqual(project(source),want)
        self.assertTrue(review(source,parse(render(want)))["accepted"])
        candidate=[(100,1100,("A",)),(1100,3100,("B",)),(3100,4100,("C",))]
        self.assertEqual(review(source,candidate)["missing_line_ms"],1000)

    def test_random_integer_time_oracle(self):
        r=random.Random(7)
        for _ in range(200):
            src=sorted([(a:=r.randrange(0,20),a+r.randrange(1,10),(f"Line {i}",))
                        for i in range(r.randrange(1,12))],key=lambda row:row[0])
            rows=parse(render(project(src)))
            for t in range(30):
                exp=tuple(line for a,b,lines in src if a<=t<b for line in lines)
                act=tuple(line for a,b,lines in rows if a<=t<b for line in lines)
                self.assertEqual(exp,act)

    def test_stage_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"source.srt";target=Path(d)/"target.srt"
            raw=render([(0,3000,("A",)),(1000,2000,("B",))])
            src.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            self.assertTrue(stage(src,target,pin)["accepted"])
            old=target.read_bytes()
            with self.assertRaises(FileExistsError):
                stage(src,target,pin)
            self.assertEqual(old,target.read_bytes())
            self.assertEqual(raw,src.read_bytes())
            with self.assertRaises(ValueError):
                parse(render([(0,1000,("A",)),(100,200,("A",))]),True)
            with self.assertRaises(ValueError):
                parse(render([(0,1000,("<i>A</i>",))]),True)
