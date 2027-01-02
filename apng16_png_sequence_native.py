"""Round-trip actual native 16-bit static PNGs through the APNG CLI."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import cv2
import numpy as np
from apng16_frames import sha
from apng16_png_sequence import static_png


def replay():
    results=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for channels,pixfmt in ((1,"gray16be"),(3,"rgb48be"),(4,"rgba64be")):
            w,h=7,5
            shape=(h,w) if channels==1 else (h,w,channels)
            originals=[((np.arange(w*h*channels,dtype=np.uint32).reshape(shape)*199+0x30ff+i*13)%65536).astype(np.uint16) for i in range(3)]
            frames=[];native=[]
            order=[2,1,0] if channels==3 else [2,1,0,3]
            for i,frame in enumerate(originals):
                original=root/f"c{channels}-{i}.png"
                bgr=frame if channels==1 else frame[:,:,order].copy()
                assert cv2.imwrite(str(original),bgr)
                raw=original.read_bytes()
                declared,samples=static_png(raw)
                if declared!=(w,h,channels) or samples!=frame.astype(">u2").tobytes():raise RuntimeError("source PNG samples")
                frames.append({"name":original.name,"sha256":sha(raw),"delay":[i+1,10]})
                native.append(bgr)
            plan={"format":"png16-sequence-v1","width":w,"height":h,"channels":channels,"plays":2,"frames":frames}
            approved=root/f"c{channels}.json";approved.write_text(json.dumps(plan),encoding="utf-8")
            pin=sha(approved.read_bytes());apng=root/f"c{channels}-out.png";directory=root/f"c{channels}-frames";repacked=root/f"c{channels}-repacked.png"
            cmd=[sys.executable,"-S","-B",str(Path(__file__).with_name("apng16_png_sequence.py"))]
            def run(args):
                return json.loads(subprocess.run(cmd+args,capture_output=True,text=True,check=True).stdout)
            first=run(["pack",str(approved),str(apng),"--plan-sha256",pin])
            verification=run(["verify",str(approved),str(apng),"--plan-sha256",pin])
            if first!=verification or not first["match"]:raise RuntimeError("pack receipt")
            decoded=subprocess.run(["ffmpeg","-v","error","-i",str(apng),"-frames:v","3","-vsync","0","-f","rawvideo","-pix_fmt",pixfmt,"-"],capture_output=True,check=True,timeout=15)
            if decoded.stdout!=b"".join(x.astype(">u2").tobytes() for x in originals):raise RuntimeError("actual APNG decoder")
            unpack=run(["unpack",str(apng),str(directory),"--source-sha256",first["apng_sha256"]])
            generated=directory/"generated-sequence.json"
            if sha(generated.read_bytes())!=unpack["generated_plan_sha256"]:raise RuntimeError("generated plan pin")
            extracted=json.loads(generated.read_text())
            for i,row in enumerate(extracted["frames"]):
                path=directory/row["name"]
                value=cv2.imread(str(path),cv2.IMREAD_UNCHANGED)
                if not np.array_equal(value,native[i]):raise RuntimeError("OpenCV static extracted sample mismatch")
            second=run(["pack",str(generated),str(repacked),"--plan-sha256",unpack["generated_plan_sha256"]])
            if first["observed"]!=second["observed"] or apng.read_bytes()!=repacked.read_bytes():
                raise RuntimeError("round trip changed exact canonical APNG")
            if any(sha((root/row["name"]).read_bytes())!=row["sha256"] for row in frames):
                raise RuntimeError("source changed")
            results.append({"channels":channels,"frames":3,"native_source_exact":True,
                            "ffmpeg_apng_samples_exact":True,"native_extracted_samples_exact":True,
                            "canonical_apng_roundtrip_identical":True,"source_files_unchanged":True})
    return {"opencv":cv2.__version__,"numpy":np.__version__,"results":results}

if __name__=="__main__":
    print(json.dumps(replay(),sort_keys=True,separators=(",",":")))
