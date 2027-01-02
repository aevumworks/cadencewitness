"""Actual FFV1 stream-copy color-declaration experiment on invented RGB tiles."""
import hashlib
import itertools
import json
import subprocess
import tempfile
from pathlib import Path
from decoded_rgb_receipt import review

COLORS=[(0,0,0),(255,255,255),(255,0,0),(0,255,0),(0,0,255),
        (230,120,30),(32,180,220),(128,128,128)]
WIDTH=32;HEIGHT=16
SOURCE=bytes(c for y in range(HEIGHT) for x in range(WIDTH) for c in COLORS[(y//8)*4+x//8])
TAGS={"bt601":"smpte170m","bt709":"bt709"}

def ff(*args):
    return subprocess.run(["ffmpeg","-y","-v","error",*map(str,args)],check=True,capture_output=True).stdout

def decoded(path,pixel):
    return ff("-i",path,"-map","0:v:0","-frames:v","1","-f","rawvideo","-pix_fmt",pixel,"-")

def tag(path):
    r=subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries",
                      "stream=color_space,color_range","-of","json",str(path)],check=True,capture_output=True)
    return json.loads(r.stdout)["streams"][0]

def main():
    results=[]
    with tempfile.TemporaryDirectory() as directory:
        d=Path(directory);raw=d/"source.rgb";raw.write_bytes(SOURCE)
        for matrix,rng in itertools.product(TAGS,("tv","pc")):
            base=d/"base.mkv"
            ff("-f","rawvideo","-pix_fmt","rgb24","-s",f"{WIDTH}x{HEIGHT}","-r","1","-i",raw,
               "-frames:v","1","-vf",f"scale=out_color_matrix={matrix}:out_range={rng},format=yuv444p",
               "-c:v","ffv1","-colorspace",TAGS[matrix],"-color_range",rng,base)
            samples=decoded(base,"yuv444p")
            for dest_matrix,dest_rng in itertools.product(TAGS,("tv","pc")):
                out=d/"candidate.mkv"
                ff("-i",base,"-map","0:v:0","-c","copy","-colorspace",TAGS[dest_matrix],
                   "-color_range",dest_rng,out)
                declared=tag(out)
                same=decoded(out,"yuv444p")==samples
                if not same or declared!={"color_space":TAGS[dest_matrix],"color_range":dest_rng}:
                    raise ValueError("declared metadata or YUV copy changed")
                r=review(SOURCE,decoded(out,"rgb24"),3)
                results.append(dict(source_matrix=matrix,source_range=rng,
                                    destination_matrix=dest_matrix,destination_range=dest_rng,
                                    yuv_unchanged=same,**r))
    print(json.dumps(dict(source_sha256=hashlib.sha256(SOURCE).hexdigest(),cases=results),indent=2))


if __name__=="__main__":
    main()
