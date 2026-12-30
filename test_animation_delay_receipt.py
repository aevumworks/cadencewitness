import importlib.util,itertools,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from animation_delay_receipt import compare,quantize_gif,quantize_gif_constrained

class DelayTests(unittest.TestCase):
    def test_cumulative_boundary_oracle(self):
        count=0
        for delays in itertools.product(range(10,40),repeat=3):
            a=list(delays);b=quantize_gif(a)
            self.assertTrue(all(x>=10 and x%10==0 for x in b))
            r=compare(a,b)
            self.assertLessEqual(r["max_abs_boundary_error_ms"],5)
            self.assertEqual(sum(b),min(range(0,sum(a)+11,10),key=lambda x:(abs(x-sum(a)),-x)))
            count+=1
        self.assertEqual(count,27000)

    def test_constrained_minimax_against_all_small_schedules(self):
        from itertools import accumulate
        values=(1,4,5,9,10,11,15,19,20,29,35)
        for delays in itertools.product(values,repeat=3):
            total=max(3,(sum(delays)+5)//10)
            candidates=([10*a,10*b,10*(total-a-b)]
                        for a in range(1,total-1) for b in range(1,total-a))
            def error(candidate):
                return max(abs(a-b) for a,b in zip(accumulate(delays),accumulate(candidate)))
            best=min(map(error,candidates))
            actual=quantize_gif_constrained(list(delays))
            self.assertEqual(sum(actual),total*10)
            self.assertEqual(error(actual),best)
            self.assertTrue(all(10<=v<=655350 and not v%10 for v in actual))
        self.assertEqual(quantize_gif_constrained([1,19,20]),[10,10,20])
        self.assertEqual(quantize_gif_constrained([1,9,10,11]),[10]*4)
        self.assertEqual(quantize_gif_constrained([655349,1,655350]),[655340,10,655350])
        self.assertEqual(quantize_gif_constrained([655350]*256),[655350]*256)
        for invalid in ([],[0],[True],[655351]):
            with self.assertRaises(ValueError):quantize_gif_constrained(invalid)

    def test_exact_unavailable_and_quantization(self):
        self.assertTrue(compare([10,20],[10,20])["matched"])
        self.assertEqual(compare([1,9,10,11],[None,0,10,10])["state"],"unavailable_delay")
        self.assertEqual(compare([10,20],[10])["state"],"different_frame_count")
        self.assertEqual(quantize_gif([17,33,41,59]),[20,30,40,60])
        with self.assertRaises(ValueError):quantize_gif([1,9,10,11])
        for x in ([0],[True],[-1],[1.5],[]):
            with self.assertRaises(ValueError):quantize_gif(x)

    def test_cli_unchanged_original(self):
        with tempfile.TemporaryDirectory() as td:
            a=Path(td)/"approved.json";b=Path(td)/"observed.json"
            a.write_text("[16,16,16,16]");b.write_text("[10,10,10,10]")
            before=a.read_bytes(),b.read_bytes()
            tool=Path(__file__).with_name("animation_delay_receipt.py")
            r=subprocess.run([sys.executable,"-S","-B",str(tool),str(a),str(b)],capture_output=True,text=True)
            self.assertEqual(r.returncode,1);self.assertEqual(json.loads(r.stdout)["final_drift_ms"],-24)
            q=subprocess.run([sys.executable,"-S","-B",str(tool),str(a),"--quantize-gif"],capture_output=True,text=True)
            self.assertEqual(q.returncode,0);self.assertEqual(json.loads(q.stdout)["delays_ms"],[20,10,20,10])
            self.assertEqual((a.read_bytes(),b.read_bytes()),before)
            a.write_text("[1,19,20]")
            q=subprocess.run([sys.executable,"-S","-B",str(tool),str(a),"--quantize-gif-constrained"],capture_output=True)
            self.assertEqual(q.returncode,0);self.assertEqual(json.loads(q.stdout)["delays_ms"],[10,10,20])
            self.assertEqual(a.read_text(),"[1,19,20]")

@unittest.skipUnless(importlib.util.find_spec("PIL"),"requires native Pillow")
class NativeDelayTests(unittest.TestCase):
    def test_actual_webp_gif_apng_timing(self):
        from animation_delay_replay import replay
        got=replay()
        expected=json.loads(Path(__file__).with_name("animation-delay-observed.json").read_text())
        self.assertEqual(got["cases"],expected["cases"])
        self.assertEqual(len(got["cases"]),5)
        self.assertTrue(all(c["routes"]["apng"]["matched"] for c in got["cases"]))
        self.assertTrue(all(r["pixels_match"] for c in got["cases"] for r in c["routes"].values()))
