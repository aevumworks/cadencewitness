import hashlib,json,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
from hevc_parameter_contract import read_contract,SCHEMA
ROOT=Path(__file__).resolve().parent
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

class HEVCContractTests(unittest.TestCase):
    def test_pin_and_exact_array_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"c.json"
            valid={"schema":SCHEMA,"source_sha256":"a"*64,"video_index":0,"length_width":4,
                   "config_parameter_sha256":{str(x):["b"*64] for x in (32,33,34)}}
            p.write_text(json.dumps(valid),encoding="utf8")
            self.assertEqual(read_contract(p,sha(p)),valid)
            with self.assertRaises(ValueError):read_contract(p,"0"*64)
            valid["config_parameter_sha256"]["33"]=[]
            p.write_text(json.dumps(valid),encoding="utf8")
            with self.assertRaises(ValueError):read_contract(p,sha(p))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"native FFmpeg required")
    def test_native_identical_samples_changed_sps_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"source.mp4";remux=root/"changed.mp4";same=root/"same.mp4";contract=root/"contract.json"
            def ff(*args):return subprocess.run(["ffmpeg","-v","error",*map(str,args)],capture_output=True,check=True,timeout=30).stdout
            ff("-f","lavfi","-i","testsrc2=size=96x64:rate=8:duration=1","-an","-c:v","libx265",
               "-x265-params","pools=1:frame-threads=1:log-level=error","-tag:v","hvc1",source)
            ff("-i",source,"-map","0:v:0","-c","copy","-tag:v","hvc1",same)
            ff("-i",source,"-map","0:v:0","-c","copy","-bsf:v","hevc_metadata=colour_primaries=9:transfer_characteristics=16:matrix_coefficients=9","-tag:v","hvc1",remux)
            def frames(p):return ff("-i",p,"-map","0:v:0","-f","framemd5","-")
            def packets(p):
                return json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_packets","-show_data_hash","sha256","-show_entries","packet=pts,dts,duration,size,data_hash","-of","json",str(p)]))["packets"]
            def cli(*args):return subprocess.run([sys.executable,str(ROOT/"hevc_parameter_contract.py"),*map(str,args)],capture_output=True,timeout=30)
            self.assertEqual(frames(source),frames(remux));self.assertEqual(packets(source),packets(remux))
            bad=cli("capture",source,"--require-source-sha256","0"*64,"--out",contract)
            self.assertEqual(bad.returncode,2);self.assertFalse(contract.exists())
            source_hash=sha(source)
            good=cli("capture",source,"--require-source-sha256",source_hash,"--out",contract)
            self.assertEqual(good.returncode,0,good.stderr);pin=sha(contract)
            self.assertEqual(json.loads(good.stdout)["contract_sha256"],pin)
            self.assertEqual(cli("capture",source,"--require-source-sha256",source_hash,"--out",contract).returncode,2)
            for p,code,changed in ((source,0,[]),(same,0,[]),(remux,1,["33"])):
                r=cli("verify",contract,p,"--require-contract-sha256",pin)
                self.assertEqual(r.returncode,code,r.stderr)
                data=json.loads(r.stdout);self.assertTrue(data["placement_policy_matches"])
                self.assertEqual(data["changed_parameter_types"],changed)
                self.assertEqual(data["matches"],code==0)
            self.assertEqual(cli("verify",contract,source,"--require-contract-sha256","0"*64).returncode,2)
            self.assertEqual(sha(source),source_hash)
            self.assertEqual(sha(contract),pin)
