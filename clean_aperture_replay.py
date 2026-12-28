"""Real FFmpeg synthetic silent MP4, differing only in sample-entry aperture declarations."""
import hashlib,json,struct,subprocess,tempfile
from pathlib import Path
from clean_aperture_receipt import inspect,compare,SCOPE

def boxlist(data,s,e):
    while s<e:
        n,k=struct.unpack_from(">I4s",data,s)
        if not 8<=n<=e-s:raise ValueError("fixture box")
        yield s,n,k;s+=n

def with_clap(data,values):
    chain=[];s,e=0,len(data)
    for k in (b"moov",b"trak",b"mdia",b"minf",b"stbl",b"stsd",b"avc1"):
        box,=[x for x in boxlist(data,s,e) if x[2]==k]
        chain.append(box);s=box[0]+(16 if k==b"stsd" else 8);e=box[0]+box[1]
    mdat,=[x for x in boxlist(data,0,len(data)) if x[2]==b"mdat"]
    assert mdat[0]+mdat[1]<=chain[0][0] # metadata at end; offsets remain unchanged
    payload=struct.pack(">IIIIiIiI",*values);clap=struct.pack(">I4s",40,b"clap")+payload
    end=chain[-1][0]+chain[-1][1];out=bytearray(data[:end]+clap+data[end:])
    for off,n,_ in chain:struct.pack_into(">I",out,off,n+40)
    return bytes(out)

def run(cmd):return subprocess.check_output(cmd,stderr=subprocess.PIPE,timeout=20)
def pixels(p,crop):
    return run(["ffmpeg","-v","error","-apply_cropping",str(crop),"-noautorotate","-i",str(p),"-an","-f","rawvideo","-pix_fmt","rgb24","-"])
def packets(p):
    return json.loads(run(["ffprobe","-v","error","-select_streams","v:0","-show_packets","-show_data_hash","sha256","-show_entries","packet=pts,dts,duration,data_hash","-of","json",str(p)]))
def replay():
    with tempfile.TemporaryDirectory(prefix="aperture-native-") as t:
        p=Path(t);base=p/"base.mp4"
        run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=96x64:rate=2","-t","1","-c:v","libx264","-pix_fmt","yuv420p","-an",str(base)])
        raw=base.read_bytes()
        specs=[("absent",None),("full",(96,1,64,1,0,1,0,1)),("crop",(80,1,48,1,0,1,0,1)),("offset",(80,1,48,1,3,2,-3,2))]
        files=[]
        for name,values in specs:
            f=p/(name+".mp4");f.write_bytes(raw if values is None else with_clap(raw,values));files.append(f)
        want={"scope":SCOPE,**inspect(files[1])};pack=packets(base);default=pixels(base,1);uncropped=pixels(base,0)
        rows=[]
        for (name,_),f in zip(specs,files):
            a=inspect(f);dec=pixels(f,1);rawpic=pixels(f,0)
            rows.append({"case":name,"declaration_match_full":compare(want,a)["matched"],"packets_and_pts_equal":packets(f)==pack,
                         "uncropped_pixels_equal":rawpic==uncropped,"container_crop_pixels_equal":dec==default,"decoded_bytes_with_crop":len(dec),"aperture":a["clean_aperture"]})
        bad=p/"bad.mp4";bad.write_bytes(with_clap(raw,(80,0,48,1,0,1,0,1)))
        try:inspect(bad)
        except ValueError:invalid=True
        else:invalid=False
        assert [x["declaration_match_full"] for x in rows]==[False,True,False,False]
        assert all(x["packets_and_pts_equal"] and x["uncropped_pixels_equal"] for x in rows)
        assert [x["container_crop_pixels_equal"] for x in rows]==[True,True,False,False]
        assert invalid
        return {"cases":rows,"invalid_denominator_refused":invalid}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
