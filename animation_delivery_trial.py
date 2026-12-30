"""Actual native file delivery control, no external media or sound."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from animation_delay_receipt import quantize_gif
ROOT=Path(__file__).resolve().parent

def trial():
    from PIL import Image
    frames=[Image.new("RGB",(8,8),c) for c in ("red","lime","blue","yellow")]
    approved=[17,33,41,59]
    with tempfile.TemporaryDirectory(prefix="animation-delivery-") as td:
        d=Path(td);before={}
        def save(name,fmt,rows,delays):
            p=d/name;kw=dict(format=fmt,save_all=True,append_images=rows[1:],duration=delays,loop=2)
            if fmt=="WEBP":kw["lossless"]=True
            rows[0].save(p,**kw);before[p]=hashlib.sha256(p.read_bytes()).hexdigest();return p
        src=save("source.webp","WEBP",frames,approved)
        exact=save("exact.png","PNG",frames,approved)
        floor=save("floor.gif","GIF",frames,approved)
        balanced=save("balanced.gif","GIF",frames,quantize_gif(approved))
        changed=save("changed.gif","GIF",list(reversed(frames)),quantize_gif(approved))
        short=save("short.gif","GIF",frames,[1,9,10,11])
        plan=[("apng_exact",exact,"exact",0),("floor_exact",floor,"exact",1),
              ("balanced_exact",balanced,"exact",1),("balanced_policy",balanced,"cumulative-gif",0),
              ("wrong_pixels",changed,"cumulative-gif",1),("missing_delay",short,"exact",2),
              ("wrong_destination",exact,"cumulative-gif",2)]
        cases=[]
        for name,path,mode,expected in plan:
            r=subprocess.run([sys.executable,"-B",str(ROOT/"animation_delivery_receipt.py"),str(src),str(path),
                              "--mode",mode,"--require-source-sha256",before[src]],capture_output=True,text=True)
            if r.returncode!=expected:raise ValueError((name,r.returncode,r.stderr))
            row={"case":name,"exit":r.returncode}
            if r.stdout:
                data=json.loads(r.stdout)
                row.update({k:data[k] for k in ("matched","pixel_roster_matches","exact_source_delays_match")})
                row["source_boundary_review"]=data["source_boundary_review"]
            cases.append(row)
        unchanged=all(hashlib.sha256(p.read_bytes()).hexdigest()==h for p,h in before.items())
        if not unchanged:raise ValueError("input mutation")
        return {"cases":cases,"originals_unchanged":unchanged}
if __name__=="__main__":print(json.dumps(trial(),indent=2,sort_keys=True))
