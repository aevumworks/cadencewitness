import hashlib
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from fractions import Fraction
from hdr_side_data_batch import read_plan,assess,read_contract_plan,assess_contracts

ROOT=Path(__file__).resolve().parent
HEADER=["id","approved_path","received_path","approved_sha256","fields","video_stream"]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()


def write(path,rows):
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f);w.writerow(HEADER);w.writerows(rows)


class HDRBatchTests(unittest.TestCase):
    def test_pinned_manifest_and_unverified_never_disappears(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);a=root/"approved";b=root/"received";a.mkdir();b.mkdir()
            source=a/"base.mkv";source.write_bytes(b"base")
            for name,raw in (("same",b"same"),("changed",b"different")):(b/(name+".mkv")).write_bytes(raw)
            manifest=root/"plan.csv";base_hash=sha(source)
            rows=[(n,"base.mkv",n+".mkv",base_hash,"mastering",0) for n in ("same","changed","missing")]
            write(manifest,rows)
            pin,plan=read_plan(manifest)
            def project(path,stream):
                v="1000" if path.name!="changed.mkv" else "4000"
                return ([Fraction(0)],[{"mastering":{"max_luminance":v},"content_light":None}]),sha(path)
            report=assess(a,b,plan,pin,project)
            self.assertEqual(report["input_ids_by_status"],{"matches":["same"],"differs":["changed"],"unverified":["missing"]})
            self.assertEqual(report["status"],"unverified")
            self.assertEqual(report["input_count"],3)
            self.assertEqual(report["manifest_sha256"],sha(manifest))
            with self.assertRaises(ValueError):assess(a,a,plan,pin,project)
            with self.assertRaises(ValueError):read_plan(manifest,"0"*64)
            def contract_csv(rows):
                with manifest.open("w",encoding="utf8",newline="") as f:
                    w=csv.writer(f);w.writerow(["id","contract_path","received_path","contract_sha256"]);w.writerows(rows)
            good=("x","base.json","same.mkv","a"*64)
            for items in ([good,("y","other.json","same.mkv","b"*64)],
                          [good,("y","base.json","other.mkv","b"*64)],
                          [("x","../base.json","same.mkv","a"*64)],
                          [("x","base.json","same.mkv","wrong")]):
                contract_csv(items)
                with self.assertRaises(ValueError):read_contract_plan(manifest)
            contract_csv([good]);pin,contract_plan=read_contract_plan(manifest)
            self.assertEqual(pin,sha(manifest))
            with self.assertRaises(ValueError):read_contract_plan(manifest,"0"*64)
            with self.assertRaises(ValueError):assess_contracts(a,a,contract_plan,pin)

            bad=[[( "x","../base.mkv","same.mkv",base_hash,"mastering",0)],
                 [("x","base.mkv","../same.mkv",base_hash,"mastering",0)],
                 [rows[0],rows[0]], [rows[0],("x","base.mkv","same.mkv",base_hash,"mastering",0)],
                 [rows[0],("x","base.mkv","other.mkv","0"*64,"mastering",0)],
                 [("x","base.mkv","same.mkv",base_hash,"mastering|mastering",0)],
                 [("x","base.mkv","same.mkv",base_hash,"mastering",32)]]
            for trial in bad:
                write(manifest,trial)
                with self.assertRaises(ValueError):read_plan(manifest)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"native FFmpeg required")
    def test_native_batch_preserves_known_differences_and_missing_files(self):
        encoders=subprocess.check_output(["ffmpeg","-hide_banner","-encoders"],text=True,stderr=subprocess.STDOUT)
        if "libx265" not in encoders:self.skipTest("native libx265 required")
        with TemporaryDirectory() as tmp:
            root=Path(tmp);a=root/"批准 空格";b=root/"接收 空格";a.mkdir();b.mkdir()
            def encode(path,peak):
                params="lossless=1:pools=none:frame-threads=1:log-level=error:repeat-headers=1:colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc:range=limited"
                if peak:params+=f":master-display=G(13250,34500)B(7500,3000)R(34000,16000)WP(15635,16450)L({peak},50):max-cll=1000,400"
                subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-f","lavfi","-i","testsrc2=size=64x64:rate=4:duration=1",
                    "-an","-vf","format=yuv420p10le","-c:v","libx265","-threads","1","-x265-params",params,str(path)],
                    capture_output=True,check=True,timeout=30)
            base=a/"baseline.mkv";encode(base,10000000)
            shutil.copyfile(base,b/"complete.mkv");encode(b/"changed.mkv",40000000)
            unknown=a/"unknown.mkv";encode(unknown,None);shutil.copyfile(unknown,b/"unknown.mkv")
            manifest=root/"contract.csv";pins={p:sha(p) for p in [*a.iterdir(),*b.iterdir()]}
            rows=[("good",base.name,"complete.mkv",pins[base],"mastering|content_light",0),
                  ("changed",base.name,"changed.mkv",pins[base],"mastering|content_light",0),
                  ("absent",base.name,"absent.mkv",pins[base],"mastering",0),
                  ("unknown",unknown.name,"unknown.mkv",pins[unknown],"mastering",0)]
            for selected,status in [(rows[:1],0),(rows[:2],1),(rows,2)]:
                write(manifest,selected)
                proc=subprocess.run([sys.executable,"-S","-B",str(ROOT/"hdr_side_data_batch.py"),str(manifest),str(a),str(b),
                    "--require-manifest-sha256",sha(manifest)],capture_output=True,timeout=60)
                self.assertEqual(proc.returncode,status,proc.stderr)
                report=json.loads(proc.stdout);self.assertEqual(report["input_count"],len(selected))
                self.assertEqual(report["input_ids_by_status"]["matches"],["good"])
                if status:self.assertEqual(report["input_ids_by_status"]["differs"],["changed"])
                if status==2:self.assertEqual(report["input_ids_by_status"]["unverified"],["absent","unknown"])
            self.assertEqual(pins,{p:sha(p) for p in pins})
            # The independent compact contract can stand in for the media
            # baseline during an actual recipient batch.
            contracts=root/"contracts";contracts.mkdir();approved_contract=contracts/"base.json"
            capture=subprocess.run([sys.executable,"-S","-B",str(ROOT/"hdr_side_data_contract.py"),"capture",str(base),
                "--field","mastering","--field","content_light","--require-approved-sha256",pins[base],"--out",str(approved_contract)],
                capture_output=True,timeout=30)
            self.assertEqual(capture.returncode,0,capture.stderr)
            cp=sha(approved_contract)
            reference_archive=root/"reference-archive";a.rename(reference_archive)
            self.assertFalse(a.exists())
            contract_rows=[("good","base.json","complete.mkv",cp),("changed","base.json","changed.mkv",cp),
                           ("absent","base.json","absent.mkv",cp),("missing-contract","missing.json","unknown.mkv",cp)]
            for selected,status in [(contract_rows[:1],0),(contract_rows[:2],1),(contract_rows,2)]:
                with manifest.open("w",encoding="utf-8-sig",newline="") as f:
                    w=csv.writer(f);w.writerow(["id","contract_path","received_path","contract_sha256"]);w.writerows(selected)
                proc=subprocess.run([sys.executable,"-S","-B",str(ROOT/"hdr_side_data_batch.py"),str(manifest),str(contracts),str(b),
                    "--contracts","--require-manifest-sha256",sha(manifest)],capture_output=True,timeout=60)
                self.assertEqual(proc.returncode,status,proc.stderr);report=json.loads(proc.stdout)
                self.assertEqual(report["input_count"],len(selected))
                self.assertEqual(report["input_ids_by_status"]["matches"],["good"])
                if status:self.assertEqual(report["input_ids_by_status"]["differs"],["changed"])
                if status==2:self.assertEqual(report["input_ids_by_status"]["unverified"],["absent","missing-contract"])
            self.assertEqual(sha(approved_contract),cp)
            reference_archive.rename(a);self.assertEqual(pins,{p:sha(p) for p in pins})
