"""One-command native HEVC policy and exact parameter delivery trial."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parent
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def trial():
    with TemporaryDirectory(prefix="hevc-delivery-trial-") as tmp:
        root=Path(tmp);contracts=root/"contracts";received=root/"received"
        contracts.mkdir();received.mkdir()
        source=root/"approved.mp4";repeat=root/"repeat.mp4"
        good=received/"unchanged.mp4";changed=received/"changed-sps.mp4";bad=received/"wrong-placement.mp4"
        contract=contracts/"approved.json";plan=root/"plan.csv"
        def ff(*args):
            return subprocess.run(["ffmpeg","-v","error",*map(str,args)],capture_output=True,check=True,timeout=45).stdout
        def encode(path,tag,repeat_headers):
            ff("-f","lavfi","-i","testsrc2=size=96x64:rate=8:duration=1","-an","-c:v","libx265",
               "-x265-params",f"pools=1:frame-threads=1:log-level=error:repeat-headers={repeat_headers}",
               "-tag:v",tag,path)
        encode(source,"hvc1",0);encode(repeat,"hev1",1)
        ff("-i",source,"-map","0:v:0","-c","copy","-tag:v","hvc1",good)
        ff("-i",source,"-map","0:v:0","-c","copy","-bsf:v","hevc_metadata=colour_primaries=9:transfer_characteristics=16:matrix_coefficients=9","-tag:v","hvc1",changed)
        ff("-i",repeat,"-map","0:v:0","-c","copy","-tag:v","hvc1",bad)
        def cli(module,args,expect):
            p=subprocess.run([sys.executable,"-B",str(ROOT/module),*map(str,args)],capture_output=True,timeout=60)
            if p.returncode!=expect:raise RuntimeError((module,p.returncode,p.stderr))
            return json.loads(p.stdout)
        pinned=sha(source)
        captured=cli("hevc_parameter_contract.py",["capture",source,"--require-source-sha256",pinned,"--out",contract],0)
        pin=captured["contract_sha256"]
        if sha(contract)!=pin:raise RuntimeError("contract mismatch")
        control=cli("hevc_sample_entry_receipt.py",[bad],1)
        if control["codec_tag"]!="hvc1" or control["packets_with_inband_parameters"]<=0:
            raise RuntimeError("wrong-placement fixture did not qualify")
        frames=lambda p:ff("-i",p,"-map","0:v:0","-f","framemd5","-")
        if frames(source)!=frames(changed):raise RuntimeError("test frame records differ")
        rows=[("correct",contract.name,good.name,pin),("changed-sps",contract.name,changed.name,pin),
              ("wrong-placement",contract.name,bad.name,pin),("missing",contract.name,"missing.mp4",pin)]
        def batch(rows,expect):
            with plan.open("w",encoding="utf8",newline="") as f:
                writer=csv.writer(f);writer.writerow(["id","contract_path","received_path","contract_sha256"]);writer.writerows(rows)
            return cli("hevc_parameter_batch.py",[plan,contracts,received,"--require-manifest-sha256",sha(plan)],expect)
        before={p:sha(p) for p in (source,repeat,good,changed,bad,contract)}
        batch(rows[:1],0);batch(rows[:3],1);final=batch(rows,2)
        groups=final["input_ids_by_status"]
        if groups!={"matches":["correct"],"differs":["changed-sps","wrong-placement"],"unverified":["missing"]}:
            raise RuntimeError("wrong final roster")
        if final["inputs"][1]["receipt"]["changed_parameter_types"]!=["33"] or not final["inputs"][1]["receipt"]["placement_policy_matches"]:
            raise RuntimeError("SPS control mismatch")
        if before!={p:sha(p) for p in before}:raise RuntimeError("source changed")
        return {"cases_by_status":groups,"batch_exits":[0,1,2],"changed_parameter_types":["33"],
                "same_decoded_source_and_changed":True,"originals_preserved":True,
                "native_tools":["ffmpeg","ffprobe"],"network_requests":0}
if __name__=="__main__":
    print(json.dumps(trial(),sort_keys=True,indent=2))
