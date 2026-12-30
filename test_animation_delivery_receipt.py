import importlib.util,json,unittest
from pathlib import Path
from animation_delivery_receipt import review

class FileDeliveryTests(unittest.TestCase):
    def test_policy_distinct_from_exact(self):
        a={"format":"WEBP","size":[4,4],"delays":[17,33,41,59],"hashes":["a","b","c","d"],"sha256":"source"}
        b={**a,"format":"GIF","delays":[20,30,40,60],"sha256":"received"}
        self.assertFalse(review(a,b,"source","exact")["matched"])
        result=review(a,b,"source","cumulative-gif")
        self.assertTrue(result["matched"]);self.assertFalse(result["exact_source_delays_match"])
        self.assertEqual(result["source_boundary_review"]["max_abs_boundary_error_ms"],3)
        self.assertFalse(result["loops_compared"]);self.assertFalse(result["wall_clock_compared"])
        for candidate in ({**b,"hashes":["a","x","c","d"]},{**b,"size":[8,2]}):
            self.assertFalse(review(a,candidate,"source","cumulative-gif")["matched"])
        with self.assertRaises(ValueError):review(a,b,"other","exact")
        with self.assertRaises(ValueError):review(a,{**b,"format":"PNG"},"source","cumulative-gif")

    def test_unknown_delay_and_known_pixel_change(self):
        a={"format":"WEBP","size":[4,4],"delays":[17,33],"hashes":["a","b"],"sha256":"source"}
        b={**a,"format":"GIF","delays":[None,30],"sha256":"received"}
        self.assertEqual(review(a,b,"source","exact")["exit"],2)
        self.assertEqual(review(a,{**b,"hashes":["a","c"]},"source","exact")["exit"],1)

@unittest.skipUnless(importlib.util.find_spec("PIL"),"requires native Pillow")
class NativeFileDeliveryTests(unittest.TestCase):
    def test_native_seven_file_verdicts(self):
        from animation_delivery_trial import trial
        data=trial()
        expected=json.loads(Path(__file__).with_name("animation-delivery-observed.json").read_text())
        self.assertEqual(data,expected)
        self.assertEqual([c["exit"] for c in data["cases"]],[0,1,1,0,1,2,2])
        self.assertTrue(data["originals_unchanged"])


    def test_native_constrained_gif_preserves_frames_and_total(self):
        from PIL import Image
        from tempfile import TemporaryDirectory
        from animation_delivery_receipt import capture
        from animation_delay_receipt import quantize_gif_constrained
        import subprocess,sys
        delays=[1,19,20];wanted=quantize_gif_constrained(delays)
        frames=[Image.new("RGB",(8,8),c) for c in ("red","green","blue")]
        with TemporaryDirectory() as tmp:
            a=Path(tmp)/"source.webp";b=Path(tmp)/"received.gif"
            frames[0].save(a,save_all=True,append_images=frames[1:],duration=delays,lossless=True,loop=2)
            frames[0].save(b,save_all=True,append_images=frames[1:],duration=wanted,loop=2)
            src,obs=capture(a),capture(b)
            self.assertEqual(src["delays"],delays)
            self.assertEqual(obs["delays"],wanted)
            report=review(src,obs,src["sha256"],"constrained-gif")
            self.assertTrue(report["matched"])
            self.assertFalse(report["exact_source_delays_match"])
            self.assertTrue(report["pixel_roster_matches"])
            self.assertEqual(report["source_boundary_review"]["final_drift_ms"],0)
            self.assertEqual(report["source_boundary_review"]["max_abs_boundary_error_ms"],9)
            with self.assertRaises(ValueError):review(src,obs,src["sha256"],"cumulative-gif")
            cmd=[sys.executable,"-B","animation_delivery_receipt.py",str(a),str(b),
                 "--require-source-sha256",src["sha256"],"--mode","constrained-gif"]
            result=subprocess.run(cmd,capture_output=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(json.loads(result.stdout),report)
