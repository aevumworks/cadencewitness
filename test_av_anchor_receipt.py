from pathlib import Path
import shutil
import tempfile
import unittest

from av_anchor_receipt import compare, load, main
from av_anchor_replay import replay


def row(key, picture, audio):
    return {"id": key, "picture_ms": picture, "audio_ms": audio}


class AnchorReceiptTest(unittest.TestCase):
    def test_exact_tolerance_and_nonzero_reference_lag(self):
        ref = [row("mark", "0", "10")]
        shifted = [row("mark", "200", "210")]
        self.assertTrue(compare(ref, shifted, mode="relative", tolerance=0)["matched"])
        self.assertFalse(compare(ref, shifted, mode="both", tolerance=0)["matched"])
        early = [row("mark", "0", "479/48")]
        result = compare(ref, early, mode="relative", tolerance="1/49")
        self.assertEqual(result["issues"][0]["delta_ms"], {"lag_ms": "-1/48"})
        self.assertTrue(compare(ref, early, mode="relative", tolerance="1/48")["matched"])

    def test_identity_and_invalid(self):
        ref = [row("a", 0, 0), row("b", 1, 1)]
        self.assertTrue(compare(ref, ref[::-1], mode="both", tolerance=0)["matched"])
        result = compare(ref, [row("a", 0, 0), row("c", 1, 1)], mode="relative", tolerance=0)
        self.assertEqual([i["status"] for i in result["issues"]], ["missing", "extra"])
        self.assertEqual(len(compare(ref, [], mode="both", tolerance=0)["issues"]), 2)
        for malformed in ([ref[0], ref[0]], [row("a", 0.1, 0)], [row("a", True, 0)]):
            with self.assertRaises(ValueError):
                compare(ref, malformed, mode="both", tolerance=0)

    def test_exact_unreduced_differences_against_fraction_oracle(self):
        from fractions import Fraction
        from random import Random
        rng=Random(52)
        def rational():
            return str(Fraction(rng.randrange(-10**22,10**22),rng.choice((1,3,48,97,1001,99991))))
        for _ in range(96):
            p,a,q,b=[rational() for _ in range(4)]
            reference=[row("mark",p,a)];candidate=[row("mark",q,b)]
            abs_p,abs_a=Fraction(q)-Fraction(p),Fraction(b)-Fraction(a)
            deltas=dict(picture_ms=abs_p,audio_ms=abs_a,lag_ms=abs_a-abs_p)
            for mode,keys in (("relative",("lag_ms",)),("absolute",("picture_ms","audio_ms")),("both",tuple(deltas))):
                for tolerance in (Fraction(0),abs(abs_p),abs(abs_a),abs(deltas["lag_ms"])):
                    errors={k:str(deltas[k]) for k in keys if abs(deltas[k])>tolerance}
                    got=compare(reference,candidate,mode=mode,tolerance=str(tolerance))
                    self.assertEqual(got["issues"],[{"id":"mark","status":"mismatch","delta_ms":errors}] if errors else [])
                    self.assertEqual(got["matched"],not errors)

    def test_cli_duplicate_json(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / "duplicate.json"
            p.write_text('[{"id":"a","id":"b","picture_ms":0,"audio_ms":0}]')
            with self.assertRaises(ValueError):
                load(p)
            self.assertEqual(main([str(p), str(p), "--mode", "both", "--tolerance-ms", "0"]), 2)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_actual_mux_anchors(self):
        cases = replay()
        def anchors(case):
            return [row(str(i), p, a) for i, (p, a) in enumerate(
                    zip(cases[case]["picture_ms"], cases[case]["pulse_ms"]))]
        reference = anchors("approved")
        for case, expected in (("approved", True), ("audio_late", False),
                               ("common_shift", True), ("mid_picture_late", False)):
            with self.subTest(case=case):
                self.assertEqual(compare(reference, anchors(case), mode="relative",
                                         tolerance=0)["matched"], expected)
        self.assertFalse(compare(reference, anchors("common_shift"), mode="absolute", tolerance=0)["matched"])
        result = compare(reference, anchors("mid_picture_late"), mode="relative", tolerance=0)
        self.assertEqual(result["issues"], [{"id": "1", "status": "mismatch", "delta_ms": {"lag_ms": "-200"}}])
