"""Four tiny native FFmpeg strict-duration controls (silent diagnostic media)."""
import hashlib,json,subprocess,tempfile,wave
from pathlib import Path
from strict_movie_duration import review

def run():
    with tempfile.TemporaryDirectory(prefix="strict film ") as td:
        d=Path(td)
        def ff(*args):
            subprocess.run(["ffmpeg","-v","error",*map(str,args)],check=True,capture_output=True,timeout=45)
        a,b,c,e=d/"1438.mov",d/"1439.mov",d/"leading.mov",d/"mixed.mov"
        common=["-video_track_timescale","240000","-movie_timescale","240000","-use_editlist","1"]
        for n,p in ((1438,a),(1439,b)):
            ff("-f","lavfi","-i","color=c=black:s=16x16:r=24000/1001","-frames:v",n,"-c:v","mpeg4","-q:v",4,"-bf",0,*common,p)
        ff("-itsoffset","0.025","-i",a,"-map","0:v","-c","copy",*common,c)
        pcm=d/"silence.wav"
        with wave.open(str(pcm),"wb") as w:
            w.setparams((1,2,48000,0,"NONE","not compressed"));w.writeframes(b"\0"*(2880000*2))
        ff("-i",a,"-i",pcm,"-map","0:v","-map","1:a","-c","copy",*common,e)
        def video_sha(p):
            # No audio in this stream hash; authored synthetic video packet bytes.
            out=subprocess.check_output(["ffmpeg","-v","error","-i",str(p),"-map","0:v","-c","copy","-f","hash","-hash","sha256","-"],timeout=30)
            return out.decode().strip()
        original={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (a,b,c,e)}
        rows=[{"case":name,**review(p,"60")} for name,p in (("short_picture",a),("long_picture",b),("leading_empty_edit",c),("exact_60_audio",e))]
        unchanged=original=={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (a,b,c,e)}
        return {"cases":rows,"frame_payload_same_for_remuxes":video_sha(a)==video_sha(c)==video_sha(e),"files_unchanged":unchanged}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
