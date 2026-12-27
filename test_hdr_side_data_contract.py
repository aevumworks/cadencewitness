import copy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from hdr_side_data_contract import construct,decode,load
from hdr_side_data_receipt import compare


class HDRContractTests(unittest.TestCase):
    def test_compact_exact_runs_and_invalid_contracts(self):
        a={"mastering":None,"content_light":{"max_content":1000,"max_average":400}}
        b={"mastering":None,"content_light":{"max_content":4000,"max_average":1000}}
        pts=[Fraction(i,4) for i in range(4)]
        source=(pts,[a,a,b,b]);fields=["content_light"]
        data=construct(source,"a"*64,fields,0)
        self.assertEqual([r["count"] for r in data["runs"]],[2,2])
        restored,selected,stream=decode(data)
        self.assertEqual(restored,source);self.assertEqual(selected,fields);self.assertEqual(stream,0)
        self.assertTrue(compare(restored,source,fields)["matches"])
        self.assertEqual(compare(restored,(pts,[a]*4),fields)["fields"]["content_light"]["first_difference"]["frame_index"],2)
        with self.assertRaises(ValueError):construct((pts,[{"mastering":None,"content_light":None}]*4),"a"*64,fields,0)
        for transform in (
            lambda d:d["runs"][0].update(count=5),
            lambda d:d["runs"][0].update(count=True),
            lambda d:d["runs"].pop(),
            lambda d:d["runs"][1].update(values=d["runs"][0]["values"]),
            lambda d:d["runs"][0]["values"]["content_light"].update(max_content=0),
            lambda d:d["pts_seconds"].__setitem__(1,"2/8"),
            lambda d:d["pts_seconds"].__setitem__(1,"0"),
            lambda d:d.update(video_stream=32),
            lambda d:d.update(approved_sha256="invalid")
        ):
            bad=copy.deepcopy(data);transform(bad)
            with self.assertRaises(ValueError):decode(bad)
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"contract.json"
            raw=json.dumps(data).encode();path.write_bytes(raw)
            pin=hashlib.sha256(raw).hexdigest()
            self.assertEqual(load(path,pin)[0],data)
            with self.assertRaises(ValueError):load(path,"0"*64)
            duplicate=raw.replace(b'"schema":',b'"schema":"cadencewitness.hdr.v1","schema":',1)
            path.write_bytes(duplicate)
            with self.assertRaises(ValueError):load(path,hashlib.sha256(duplicate).hexdigest())
