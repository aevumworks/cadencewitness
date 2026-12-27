import csv,hashlib,json,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
from hdr_side_data_batch import read_contract_plan
from hevc_parameter_batch import assess
from hevc_parameter_contract import capture
from hevc_sample_entry_receipt import review as placement_review

ROOT=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def manifest(path,rows):
    with path.open("w",encoding="utf8",newline="") as f:
        w=csv.writer(f);w.writerow(["id","contract_path","received_path","contract_sha256"]);w.writerows(rows)

class HEVCBatchTests(unittest.TestCase):
    def test_manifest_and_missing_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);ar=root/"approved";rr=root/"received";ar.mkdir();rr.mkdir();m=root/"plan.csv"
            (ar/"c").write_bytes(b"fake")
            (rr/"a").write_bytes(b"exact");(rr/"b").write_bytes(b"different")
            rows=[("match","c","a","a"*64),("diff","c","b","a"*64),("missing","c","missing","a"*64)]
            manifest(m,rows);pin,plan=read_contract_plan(m,sha(m))
            def review(a,p,b):return {"matches":b.name=="a"}
            r=assess(ar,rr,plan,pin,review)
            self.assertEqual(r["input_ids_by_status"],{"matches":["match"],"differs":["diff"],"unverified":["missing"]})
            with self.assertRaises(ValueError):read_contract_plan(m,"0"*64)
            with self.assertRaises(ValueError):assess(ar,ar,plan,pin,review)
            for row in (("other","c","../escape","a"*64),("other","c","a","a"*64),("match","c","new","a"*64),("other","c","new","b"*64)):
                manifest(m,rows+[row])
                with self.assertRaises(ValueError):read_contract_plan(m,sha(m))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"native tools required")
    def test_native_batch_parameter_and_placement_distinction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);ar=root/"contracts";rr=root/"received";ar.mkdir();rr.mkdir()
            source=root/"source.mp4";good=rr/"good.mp4";changed=rr/"changed.mp4";repeat=rr/"relabel.mp4"
            def ff(*args):subprocess.run(["ffmpeg","-v","error",*map(str,args)],capture_output=True,timeout=30,check=True)
            ff("-f","lavfi","-i","testsrc2=size=96x64:rate=8:duration=1","-an","-c:v","libx265",
               "-x265-params","pools=1:frame-threads=1:log-level=error","-tag:v","hvc1",source)
            ff("-i",source,"-map","0:v:0","-c","copy","-tag:v","hvc1",good)
            ff("-i",source,"-map","0:v:0","-c","copy","-bsf:v","hevc_metadata=colour_primaries=9:transfer_characteristics=16:matrix_coefficients=9","-tag:v","hvc1",changed)
            # Direct hvc1 encoding can remove repeated headers in some
            # FFmpeg versions. Deliberately reproduce the proven tag-only
            # stream-copy control instead, and qualify the negative fixture.
            repeated_source=root/"repeated-source.mp4"
            ff("-f","lavfi","-i","testsrc2=size=96x64:rate=8:duration=1","-an","-c:v","libx265",
               "-x265-params","pools=1:frame-threads=1:log-level=error:repeat-headers=1","-tag:v","hev1",repeated_source)
            ff("-i",repeated_source,"-map","0:v:0","-c","copy","-tag:v","hvc1",repeat)
            placement=placement_review(repeat)
            self.assertEqual(placement["codec_tag"],"hvc1")
            self.assertGreater(placement["packets_with_inband_parameters"],0)
            self.assertFalse(placement["matches"])
            contract=ar/"approved.json";capture(source,sha(source),0,contract);pin=sha(contract)
            m=root/"plan.csv"
            rows=[("good",contract.name,good.name,pin),("changed",contract.name,changed.name,pin),
                  ("wrong-placement",contract.name,repeat.name,pin),("missing",contract.name,"missing.mp4",pin),
                  ("missing-contract","absent.json","missing-2.mp4","0"*64)]
            def run(rows):
                manifest(m,rows)
                proc=subprocess.run([sys.executable,str(ROOT/"hevc_parameter_batch.py"),str(m),str(ar),str(rr),
                     "--require-manifest-sha256",sha(m)],capture_output=True,timeout=60)
                return proc.returncode,json.loads(proc.stdout)
            before={p:sha(p) for p in (source,good,changed,repeat,contract)}
            code,r=run(rows[:1]);self.assertEqual(code,0)
            code,r=run(rows[:3]);self.assertEqual(code,1)
            code,r=run(rows);self.assertEqual(code,2)
            self.assertEqual(r["input_ids_by_status"],{"matches":["good"],"differs":["changed","wrong-placement"],"unverified":["missing","missing-contract"]})
            self.assertEqual(r["inputs"][1]["receipt"]["changed_parameter_types"],["33"])
            self.assertTrue(r["inputs"][1]["receipt"]["placement_policy_matches"])
            self.assertFalse(r["inputs"][2]["receipt"]["placement_policy_matches"])
            self.assertEqual(r["inputs"][0]["received_sha256"],sha(good))
            self.assertEqual(before,{p:sha(p) for p in before})
