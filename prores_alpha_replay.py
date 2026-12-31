"""Native synthetic two-frame ProRes 4444 alpha controls."""
import json,tempfile,subprocess
from pathlib import Path
from prores_alpha_receipt import inspect

def fixture():
    return bytes(v for f in range(2) for y in range(16) for x in range(16) for v in (40,120,210,(x*17+f*12)%256))
def replay():
    rows=[];raw=fixture()
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        for name,bits,changed in (("without_alpha",0,False),("alpha8",8,False),("alpha16",16,False),("late_changed",16,True)):
            source=bytearray(raw)
            if changed:source[16*16*4+3::4]=bytes([255])*256
            i=root/"source.rgba";o=root/(name+".mov");i.write_bytes(source)
            subprocess.run(["ffmpeg","-y","-v","error","-f","rawvideo","-pixel_format","rgba","-video_size","16x16","-framerate","2","-i",str(i),"-c:v","prores_ks","-profile:v","4","-pix_fmt","yuva444p10le","-alpha_bits",str(bits),"-threads","1",str(o)],check=True,capture_output=True,timeout=25)
            for tolerance in (0,1):rows.append({"case":name,"tolerance":tolerance,"receipt":inspect(o,raw,16,16,tolerance)})
    return {"version":subprocess.check_output(["ffmpeg","-version"],text=True).splitlines()[0],"cases":rows}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,separators=(",",":")))
