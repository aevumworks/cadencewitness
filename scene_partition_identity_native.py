"""Native silent FFV1 trim controls, independent raw-frame oracle."""
import hashlib
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from scene_partition_identity import review

def ff(*args,data=None):
    return subprocess.run(["ffmpeg","-v","error",*args],input=data,capture_output=True,check=True).stdout

def ledger(raw):
    if len(raw)%4096:raise ValueError("partial frame")
    return [hashlib.sha256(raw[i:i+4096]).hexdigest() for i in range(0,len(raw),4096)]

def decode(path):
    return ff("-i",str(path),"-map","0:v:0","-pix_fmt","gray","-f","rawvideo","-")

def run():
    with TemporaryDirectory(prefix="scene identity ") as tmp:
        path=Path(tmp)/"source.mkv"
        raw=b"".join(bytes([i+1])*16+bytes([255*((i//10)%2)])*(4096-16) for i in range(40))
        ff("-f","rawvideo","-pixel_format","gray","-video_size","64x64","-framerate","10","-i","-","-an","-c:v","ffv1",str(path),data=raw)
        assert decode(path)==raw
        plan={"source":ledger(raw),"cuts":[10,20,30]}
        reports={}
        for label,starts in [("correct",[0,10,20,30]),("shifted",[1,11,19,29])]:
            received=[]
            for n,start in enumerate(starts):
                dst=Path(tmp)/f"{label}-{n}.mkv"
                ff("-i",str(path),"-vf",f"trim=start_frame={start}:end_frame={start+10},setpts=PTS-STARTPTS","-an","-c:v","ffv1",str(dst))
                hashes=ledger(decode(dst))
                assert len(hashes)==10
                received.append(hashes)
            reports[label]=review(plan,received)
        assert reports["correct"]["matched"]
        assert all(r["status"]=="differs" for r in reports["shifted"]["slots"])
        return reports

if __name__=="__main__":print(json.dumps(run(),indent=2,sort_keys=True))
