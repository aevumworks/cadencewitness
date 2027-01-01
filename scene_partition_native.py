"""Actual offline FFV1 files and FFmpeg scene filter; synthetic silent slides."""
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from scene_partition_receipt import partition,review

def run():
    rows=[]
    with TemporaryDirectory(prefix="scene coverage ") as tmp:
        for fps in (10,24):
            for holds in ([9],[4,7],[3,9,4],[7,2,5,11],[1,8,1],[3,4,3,6,5]):
                frames=[]
                for i,n in enumerate(holds):
                    frames.extend([bytes([255*(i%2)])*(32*24*3)]*n)
                path=Path(tmp)/"slides.mkv"
                subprocess.run(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s","32x24","-r",str(fps),"-i","pipe:","-an","-c:v","ffv1",str(path)],input=b"".join(frames),check=True,capture_output=True)
                probe=subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-count_frames","-show_entries","stream=nb_read_frames","-of","json",str(path)],capture_output=True,check=True)
                total=int(json.loads(probe.stdout)["streams"][0]["nb_read_frames"])
                if total!=len(frames):raise ValueError("decoded frame count differs")
                # Use decoded frame index, not rounded container presentation milliseconds.
                result=subprocess.run(["ffmpeg","-hide_banner","-i",str(path),"-vf",f"settb=expr=1/{fps},setpts=N,select='gt(scene,0.4)',showinfo","-an","-f","null","-"],capture_output=True,check=True)
                cuts=[int(x) for x in re.findall(rb"n:\s*\d+\s+pts:\s*(-?\d+)\s+pts_time:",result.stderr)]
                oracle=[sum(holds[:i]) for i in range(1,len(holds))]
                plan={"total_frames":total,"cuts":cuts}
                complete=partition(len(frames),cuts)
                naive=[list(p) for p in zip(cuts,cuts[1:])]
                good=review(plan,complete);bad=review(plan,naive)
                if cuts!=oracle or not good["matched"] or bad["matched"]:raise ValueError("unexpected native boundary or partition")
                rows.append({"fps":fps,"holds":holds,"detected":cuts,"naive":bad,"complete":good})
    version=subprocess.run(["ffmpeg","-version"],capture_output=True,check=True,text=True).stdout.split()[2]
    return {"ffmpeg":version,"cases":rows}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
