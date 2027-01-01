"""Actual FFmpeg/libass rendering at exact synthetic word boundaries."""
import argparse,hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from test_gemini_word_ass import source

ROOT=Path(__file__).resolve().parent
FRAMES=[0,9,10,20,33,34,41,42,60,75,76,90]
W,H=320,180

def run(preview=None):
    raw=json.dumps(source()).encode()
    with tempfile.TemporaryDirectory(prefix="word-ass-demo-") as td:
        d=Path(td);src=d/"raw.json";target=d/"words.ass";src.write_bytes(raw)
        q=subprocess.run([sys.executable,"-S","-B",str(ROOT/"gemini_word_ass.py"),str(src),"--require-source-sha256",hashlib.sha256(raw).hexdigest(),"--step","0","--content","0"],
            capture_output=True,check=True,timeout=15)
        target.write_bytes(q.stdout)
        command=["ffmpeg","-v","error","-nostdin","-f","lavfi","-i",f"color=c=black:s={W}x{H}:r=100:d=1",
          "-vf","ass=words.ass,select="+"+".join(f"eq(n\\,{i})" for i in FRAMES),
          "-fps_mode","passthrough","-pix_fmt","rgb24","-f","rawvideo","-"]
        result=subprocess.run(command,cwd=d,capture_output=True,check=True,timeout=30).stdout
        assert len(result)==len(FRAMES)*W*H*3
        rows=[]
        for j,frame in enumerate(FRAMES):
            raster=result[j*W*H*3:(j+1)*W*H*3]
            yellow=[];white=0
            for i in range(0,len(raster),3):
                r,g,b=raster[i:i+3]
                if r>150 and g>150 and b<100:yellow.append((i//3)%W)
                if min(r,g,b)>170 and max(r,g,b)-min(r,g,b)<30:white+=1
            if 10<=frame<34:state="word_one"
            elif 34<=frame<42:state="gap"
            elif 42<=frame<76:state="word_two"
            else:state="off"
            if state=="off":assert not yellow and white==0,(frame,len(yellow),white)
            elif state=="gap":assert not yellow and white>0,(frame,len(yellow),white)
            else:assert yellow and white>0,(frame,len(yellow),white)
            centroid=sum(yellow)//len(yellow) if yellow else None
            if state=="word_one":assert centroid<W//2
            if state=="word_two":assert centroid>W//2
            rows.append({"frame":frame,"tick_ms":frame*10,"state":state,"yellow_present":bool(yellow),"white_present":bool(white)})
        if preview is not None:
            from PIL import Image,ImageDraw
            sheet=Image.new("RGB",(640,404),(18,26,38));draw=ImageDraw.Draw(sheet)
            chosen=(9,20,34,60)
            for i,k in enumerate(chosen):
                j=FRAMES.index(k);offset=j*W*H*3
                panel=Image.frombytes("RGB",(W,H),result[offset:offset+W*H*3])
                x=(i%2)*320;y=(i//2)*202
                sheet.paste(panel,(x,y+22))
                draw.text((x+8,y+4),f"{k*10:03d} ms · {rows[j]['state'].replace('_',' ')}",fill=(230,242,255))
            with Path(preview).open("xb") as f:sheet.save(f,format="PNG")
        assert src.read_bytes()==raw
        return {"ass_sha256":hashlib.sha256(q.stdout).hexdigest(),"fps":100,"size":[W,H],"rendered_checks":rows,
                "scope":"actual FFmpeg/libass synthetic English cue; no speech, audio or physical display fixture"}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--preview",type=Path);a=p.parse_args()
    print(json.dumps(run(a.preview),sort_keys=True,separators=(",",":")))
