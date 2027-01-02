"""Actual silent FFmpeg mov_text roundtrip; fictional plain-text cue intervals."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

from subtitle_overlap_receipt import parse, project, render, review

CASES=[
 [(100,2100),(1100,3100),(3100,4100)],
 [(100,4000),(1100,2100)],[(100,1100),(100,2100)],
 [(100,2100),(1100,2100)],[(100,1000),(1000,2000)],
 [(100,1000),(1500,2300)],[(100,1100),(200,1200),(300,1300)],
 [(100,3000),(400,900),(1000,2000)],[(100,150),(110,160)],
 [(100,101),(101,102)],[(100,1000),(999,2000)],[(100,2000),(100,2000)],
 [(100,1000),(1200,1300),(1300,2200)],[(100,2100),(1100,3100),(2100,4100)],
 [(100,500),(200,300),(300,400)],[(100,2100)]]

def ff(*args):
    subprocess.run([os.environ.get("FFMPEG","ffmpeg"),"-y","-v","error",*map(str,args)],check=True,capture_output=True)

def main():
    results=[]
    with tempfile.TemporaryDirectory() as folder:
        d=Path(folder)
        video=d/"base.mp4"
        ff("-f","lavfi","-i","color=c=black:s=32x32:r=25:d=5","-c:v","libx264",video)
        for n,intervals in enumerate(CASES):
            rows=[(a,b,(f"Line {i+1}",)) for i,(a,b) in enumerate(intervals)]
            source=parse(render(rows),True)
            for mode,plan in (("raw",source),("line-stack",project(source))):
                s=d/"input.srt";o=d/"output.mp4";back=d/"back.srt"
                s.write_bytes(render(plan))
                ff("-i",video,"-i",s,"-map","0:v:0","-map","1:s:0","-c:v","copy","-c:s","mov_text",o)
                ff("-i",o,"-map","0:s:0",back)
                try:
                    r=review(source,parse(back.read_bytes()))
                except ValueError:
                    if mode=="line-stack":
                        raise
                    r=dict(accepted=False,wrong_intervals=None,wrong_ms=None,missing_line_ms=None)
                results.append(dict(case=n,mode=mode,**r))
                if mode=="line-stack" and not r["accepted"]:
                    raise ValueError(f"line stack failed: {n} {r}")
    print(json.dumps(results,indent=2))

if __name__=="__main__":
    main()
