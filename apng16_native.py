"""Actual 16-bit APNG files, OpenCV animation paths and FFmpeg controls."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import cv2
import numpy as np
from apng16_frames import inspect,sha


def replay():
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for channels,pixfmt in ((1,"gray16be"),(3,"rgb48be"),(4,"rgba64be")):
            width,height=4,3
            shape=(height,width) if channels==1 else (height,width,channels)
            # Same coarse high bits, distinguish different low bits.
            frames=[(np.arange(width*height*channels,dtype=np.uint16).reshape(shape)*1024+0x3300+i*7).astype(np.uint16) for i in range(3)]
            raws=[f.astype(">u2").tobytes() for f in frames]
            frames_plan=[]
            for i,raw in enumerate(raws):
                name=f"c{channels}-{i}.raw";(root/name).write_bytes(raw)
                frames_plan.append({"name":name,"sha256":sha(raw),"delay":[i+1,10]})
            plan={"width":width,"height":height,"channels":channels,"plays":2,"frames":frames_plan}
            source=root/f"c{channels}.json";source.write_text(json.dumps(plan),encoding="utf-8")
            pin=sha(source.read_bytes());path=root/f"c{channels}.png"
            cmd=[sys.executable,"-S","-B",str(Path(__file__).with_name("apng16_frames.py"))]
            packed=subprocess.run(cmd+["pack",str(source),str(path),"--plan-sha256",pin],check=True,capture_output=True,text=True)
            verified=subprocess.run(cmd+["verify",str(source),str(path),"--plan-sha256",pin],check=True,capture_output=True,text=True)
            if json.loads(packed.stdout)!=json.loads(verified.stdout):raise RuntimeError("receipt mismatch")
            # External native decoder validates final actual 16-bit samples independently.
            decoded=subprocess.run(["ffmpeg","-v","error","-i",str(path),"-frames:v","3","-vsync","0","-f","rawvideo","-pix_fmt",pixfmt,"-"],capture_output=True,check=True,timeout=15)
            if decoded.stdout!=b"".join(raws):raise RuntimeError(f"FFmpeg decoded sample mismatch: {channels}")
            ok,animation=cv2.imreadanimation(str(path))
            if not ok:raise RuntimeError("OpenCV decoder refused fixture")
            read={"frame_count":len(animation.frames),"dtypes":[str(x.dtype) for x in animation.frames],
                  "shapes":[list(x.shape) for x in animation.frames]}
            # OpenCV expects BGR/BGRA; reverse only RGB channels when constructing the writer fixture.
            native=[]
            for f in frames:
                if channels==3:native.append(f[:,:,::-1].copy())
                elif channels==4:native.append(f[:,:,[2,1,0,3]].copy())
                else:native.append(f)
            read.update({"exact_samples":len(animation.frames)==len(native) and all(np.array_equal(x,y) for x,y in zip(animation.frames,native)),
                         "durations_ms":list(map(int,animation.durations)),"loop_count":int(animation.loop_count)})
            a=cv2.Animation();a.frames=tuple(native);a.durations=(100,200,300);a.loop_count=2
            native_path=root/f"cv-{channels}.png"
            try:
                success=bool(cv2.imwriteanimation(str(native_path),a))
            except cv2.error:
                success=False
            write={"success":success,"depth":None,"exact_16bit_receipt":False}
            if success:
                output=native_path.read_bytes()
                if output[:8]!=b"\x89PNG\r\n\x1a\n":raise RuntimeError("not PNG")
                write["depth"]=int(output[24])
                try:
                    write["exact_16bit_receipt"]=(inspect(output)==json.loads(verified.stdout)["observed"])
                except ValueError:
                    pass
            if any(sha((root/r["name"]).read_bytes())!=r["sha256"] for r in frames_plan):
                raise RuntimeError("source frame altered")
            rows.append({"channels":channels,"actual_source_depth":16,"packed_match":True,
                         "independent_ffmpeg_samples_match":True,"opencv_read":read,"opencv_write":write})
    return {"opencv":cv2.__version__,"numpy":np.__version__,"rows":rows}


if __name__=="__main__":
    print(json.dumps(replay(),sort_keys=True,separators=(",",":")))
