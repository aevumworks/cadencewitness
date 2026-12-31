"""Native AAC priming and final padded-frame controls for an exclusive limit."""
import json,subprocess,tempfile,wave
from pathlib import Path
from strict_movie_duration import review

def run():
    with tempfile.TemporaryDirectory(prefix="AAC duration ") as d:
        root=Path(d);base=root/"base.mov"
        common=["-video_track_timescale","240000","-movie_timescale","240000","-use_editlist","1"]
        def ff(*args):
            subprocess.run(["ffmpeg","-v","error",*map(str,args)],capture_output=True,check=True,timeout=45)
        ff("-f","lavfi","-i","color=c=black:s=16x16:r=24000/1001","-frames:v",1438,"-c:v","mpeg4","-q:v",4,"-bf",0,*common,base)
        rows=[]
        for samples in (2878000,2880000,2880001):
            wav=root/f"{samples}.wav";dest=root/f"{samples}.mp4"
            with wave.open(str(wav),"wb") as w:
                w.setparams((1,2,48000,0,"NONE","not compressed"));w.writeframes(b"\0"*(samples*2))
            ff("-i",base,"-i",wav,"-map","0:v","-map","1:a","-c:v","copy","-c:a","aac","-b:a","16k",*common,dest)
            rows.append({"source_samples":samples,**review(dest,"60")})
        return {"cases":rows}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
