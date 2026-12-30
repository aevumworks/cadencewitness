import hashlib,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from hls_vtt_receipt import MOD,review

TEXT="港灯亮了"
A="A\n00:00:00.750 --> 00:00:01.250\n"+TEXT
B="B\n00:00:01.500 --> 00:00:01.625\n"+TEXT
H0=f"WEBVTT\nX-TIMESTAMP-MAP=LOCAL:00:00:00.000,MPEGTS:{MOD-90000}"
H1="WEBVTT\nX-TIMESTAMP-MAP=LOCAL:00:00:01.000,MPEGTS:0"
PLAN=dict(origin=MOD-90000,segments={"s0":[0,90000],"s1":[90000,180000]},
          cues={"A":[67500,112500,TEXT],"B":[135000,146250,TEXT]},probe=99000)


def cases():
    base=H1+"\n\n"+A+"\n\n"+B
    return [("approved",base,["A","B"],0),
            ("missing_boundary_copy",H1+"\n\n"+B,["A","B"],1),
            ("clipped",base.replace("00:00:00.750","00:00:01.000"),["A","B"],1),
            ("wrong_local",base.replace("LOCAL:00:00:01.000","LOCAL:00:00:00.000"),["A","B"],1),
            ("wrong_pts",base.replace("MPEGTS:0","MPEGTS:90000"),["A","B"],1),
            ("dedup_by_text",base,["A"],1)]


class HLSVTTTests(unittest.TestCase):
    def test_six_cli_controls(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/"p.json";o=Path(root)/"o.json"
            raw=json.dumps(PLAN).encode();p.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            for name,second,ids,code in cases():
                # Literal sidecars are emitted and independently read back.
                for n,t in [("s0",H0+"\n\n"+A),("s1",second)]:
                    (Path(root)/(n+".vtt")).write_text(t,encoding="utf8")
                obs=dict(segments={n:(Path(root)/(n+".vtt")).read_text(encoding="utf8") for n in ("s0","s1")},logical_ids=ids)
                o.write_text(json.dumps(obs),encoding="utf8")
                proc=subprocess.run([sys.executable,"-O","-S","-B",str(Path(__file__).with_name("hls_vtt_receipt.py")),str(p),str(o),"--require-plan-sha256",pin],capture_output=True,timeout=10)
                self.assertEqual(proc.returncode,code,name)
                r=json.loads(proc.stdout)
                if name=="missing_boundary_copy":self.assertEqual(r["probe"],{"expected":["A"],"observed":[]})
                if name=="clipped":self.assertEqual(r["probe"]["observed"],["A"])
                if name in ("wrong_local","wrong_pts"):self.assertEqual(r["segments"]["s1"]["changed"],["A","B"])
                if name=="dedup_by_text":self.assertTrue(r["physical_matches"])
            proc=subprocess.run([sys.executable,"-S","-B",str(Path(__file__).with_name("hls_vtt_receipt.py")),str(p),str(o),"--require-plan-sha256","0"*64],capture_output=True,timeout=10)
            self.assertEqual(proc.returncode,2)
