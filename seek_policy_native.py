"""Actual FFmpeg interior-time seeks and explicit CFR presentation snap controls."""
import json
from pathlib import Path
import tempfile
from seek_frame_native import run,frame,identity,W,H,SIZE
from seek_policy_receipt import review,select

INDEXES=[0,1,5,9,10,15,18,19]


def study():
    with tempfile.TemporaryDirectory(prefix="seek-policy-") as td:
        d=Path(td);src=d/"source.mp4";control=d/"ordinary.mp4";cut=d/"single.mp4"
        def encode(path,labels):
            run(["-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r","10","-i","pipe:0","-an",
                 "-c:v","libx264","-profile:v","baseline","-pix_fmt","yuv420p","-g","10","-keyint_min","10","-sc_threshold","0","-bf","0",str(path)],
                b"".join(frame(i) for i in labels))
        encode(src,range(40));encode(control,range(5,25))
        run(["-ss","0.5","-i",str(src),"-t","2.0","-an","-c","copy",str(cut)])
        plan={"fps":[10,1],"labels":list(range(5,25)),"policy":"first-at-or-after",
              "requests":{str(i):[2*idx+1,20] for i,idx in enumerate(INDEXES)}}
        present=dict(plan,policy="presentation")
        results={}
        for name,path in (("ordinary",control),("single_edit",cut)):
            results[name]={}
            for mode in ("input","output"):
                obs={};snap={}
                for k,pair in plan["requests"].items():
                    def get(t):
                        pos=["-ss",t,"-i",str(path)] if mode=="input" else ["-i",str(path),"-ss",t]
                        raw=run([*pos,"-an","-frames:v","1","-f","rawvideo","-pix_fmt","rgb24","pipe:1"])
                        if not raw:return {"status":"no_frame"}
                        if len(raw)!=SIZE:return {"status":"unavailable"}
                        return {"status":"frame","label":identity(raw)}
                    obs[k]=get(f"{pair[0]/pair[1]:.2f}")
                    exact=select(present["labels"],present["fps"],pair,"presentation")["timestamp"]
                    snap[k]=get(f"{exact[0]/exact[1]:.1f}")
                results[name][mode]={"ordinary_seek":obs,"snapped_seek":snap,
                                     "ordinary_next":review(plan,obs)["matched"],
                                     "ordinary_presentation":review(present,obs)["matched"],
                                     "snap_presentation":review(present,snap)["matched"]}
        return {"plan":plan,"presentation_plan":present,"results":results}


if __name__=="__main__":
    print(json.dumps(study(),sort_keys=True,indent=2))
