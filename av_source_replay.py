"""Generated non-music diagnostic signals and solid frames; no external media."""
import argparse,collections,itertools,json,tempfile,subprocess
from pathlib import Path
from av_source_receipt import review,digest
def ff(*args):
    subprocess.run(["ffmpeg","-v","error","-y",*map(str,args)],check=True,capture_output=True,timeout=30)

def make(path,width,channels,color,frequency,video_default,audio_default):
    ff("-f","lavfi","-i",f"color=c={color}:s={width}x{width}:r=4:d=0.5",
       "-f","lavfi","-i",f"sine=frequency={frequency}:sample_rate=8000:d=0.5",
       "-map","0:v","-map","1:a","-c:v","ffv1","-pix_fmt","yuv420p",
       "-c:a","flac","-sample_fmt","s16","-ac",channels,
       "-disposition:v:0","default" if video_default else "0",
       "-disposition:a:0","default" if audio_default else "0",path)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--moviepy",action="store_true");a=p.parse_args()
    if a.moviepy:
        from moviepy.video.io.ffmpeg_tools import ffmpeg_merge_video_audio
    counts=collections.Counter();rows=[]
    for sizes,channels,defaults in itertools.product(((32,64),(64,32),(32,32)),((1,2),(2,1),(1,1)),((True,True),(False,True))):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);v=p/"video.mkv";audi=p/"audio.mkv";out=p/"out.mkv";fixed=p/"fixed.mkv"
            make(v,sizes[0],channels[0],"red",880,defaults[0],defaults[0])
            make(audi,sizes[1],channels[1],"blue",440,defaults[1],defaults[1])
            pins=digest(v),digest(audi)
            if a.moviepy:ffmpeg_merge_video_audio(str(v),str(audi),str(out),logger=None)
            else:ff("-i",audi,"-i",v,"-vcodec","copy","-acodec","copy",out)
            ff("-i",audi,"-i",v,"-map","1:v:0","-map","0:a:0","-c","copy",fixed)
            for route,path in (("native",out),("explicit",fixed)):
                r=review(v,audi,path,0,0,*pins)
                good=(r["video_match"],r["audio_match"])
                if route=="explicit":assert all(good)
                counts[(route,*good)]+=1
                rows.append({"sizes":sizes,"channels":channels,"defaults":defaults,"route":route,"video_match":good[0],"audio_match":good[1]})
            assert (digest(v),digest(audi))==pins
    assert counts[("explicit",True,True)]==18 and counts[("native",True,True)]<18
    print(json.dumps({"counts":{"-".join(map(str,k)):v for k,v in counts.items()},"rows":rows},sort_keys=True))

if __name__=="__main__":main()
