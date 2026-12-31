import unittest
from animation_option_preflight import preflight

class Tests(unittest.TestCase):
    def test_scalar_exact_and_cardinality(self):
        for v,ready in [(100,True),([100]*3,True),([],False),([100]*2,False),([100]*4,False)]:
            self.assertEqual(preflight({"format":"GIF","source_frames":3,"options":{"duration":v}})["ready"],ready)
    def test_multiple_named_issues(self):
        r=preflight({"format":"PNG","source_frames":3,"options":{"duration":[1],"disposal":[0]*4,"blend":0}})
        self.assertEqual([x["field"] for x in r["issues"]],["disposal","duration"])
    def test_value_type_and_bounds(self):
        for v in (True,1.5,-1,2**31):
            self.assertFalse(preflight({"format":"WEBP","source_frames":2,"options":{"duration":v}})["ready"])
    def test_unsupported_option(self):
        with self.assertRaises(ValueError):preflight({"format":"WEBP","source_frames":3,"options":{"blend":0}})
