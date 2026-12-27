import importlib.util
import unittest


@unittest.skipUnless(importlib.util.find_spec("PIL"),"optional Pillow")
class WebPBlendTests(unittest.TestCase):
    def test_native_blend_changes_playback_not_encoded_tiles(self):
        from PIL import features
        if not features.check("webp"):
            self.skipTest("Pillow libwebp unavailable")
        from webp_blend_replay import replay,R,B,T
        result=replay()
        for kind,case in result["cases"].items():
            a,b=case["blend"],case["replace"]
            self.assertTrue(case["only_blend_flag_changed"])
            for key in ("size","loop"):
                self.assertEqual(a[key],b[key])
            self.assertEqual(a["size"],[4,2]);self.assertEqual(a["loop"],2)
            self.assertEqual([f["duration"] for f in a["frames"]],[40,70])
            self.assertEqual([(f["timestamp"],f["duration"]) for f in a["playback"]],[(0,40),(40,70)])
            self.assertEqual([(f["timestamp"],f["duration"]) for f in a["playback"]],
                             [(f["timestamp"],f["duration"]) for f in b["playback"]])
            for i,(x,y) in enumerate(zip(a["frames"],b["frames"])):
                self.assertEqual({k:v for k,v in x.items() if k!="flag"},
                                 {k:v for k,v in y.items() if k!="flag"})
                if i==0:self.assertEqual(x["flag"],y["flag"])
                else:
                    self.assertEqual(x["flag"],0);self.assertEqual(y["flag"],2)
                    self.assertEqual([x[k] for k in ("x","y","width","height")],[2,0,2,2])
            self.assertEqual(a["playback"][0],b["playback"][0])
            if kind=="transparent":
                self.assertEqual(a["frames"][1]["tile_rgba"],list(map(list,[T,B,B,T])))
                self.assertEqual(a["playback"][1]["rgba"],list(map(list,[R,R,R,B,R,R,B,R])))
                self.assertEqual(b["playback"][1]["rgba"],list(map(list,[R,R,T,B,R,R,B,T])))
            else:
                self.assertEqual(a["frames"][1]["tile_rgba"],list(map(list,[B]*4)))
                self.assertEqual(a["playback"],b["playback"])
