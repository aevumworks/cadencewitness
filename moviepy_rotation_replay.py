"""Detect divergence between rotation declaration and native decoded frame."""
import os,json,subprocess,tempfile,importlib.metadata
from pathlib import Path
import numpy as np
import imageio_ffmpeg
kind=os.environ.get("ROTATION_FFMPEG","system")
explicit=os.environ.get("ROTATION_CONTROL","0")=="1"
binary="/usr/bin/ffmpeg" if kind=="system" else imageio_ffmpeg.get_ffmpeg_exe()
os.environ["FFMPEG_BINARY"]=binary
import moviepy
from moviepy import VideoFileClip

def run(args):
 return subprocess.check_output(args,stderr=subprocess.PIPE,timeout=30)
def ff(*args):
 return run([binary,"-nostdin","-v","error",*map(str,args)])
def decode(path,noauto):
 return run([binary,"-nostdin","-v","error",*(["-noautorotate"] if noauto else []),"-i",str(path),"-frames:v","1","-pix_fmt","rgb24","-f","rawvideo","-"])
def trial(root,w,h,angle,flip):
 base=root/f"{w}-{h}-base.mp4";target=root/f"{w}-{h}-{angle}-{flip}.mp4"
 if not base.exists():
  # Deterministically asymmetric synthetic pattern, no external footage.
  a=np.zeros((h,w,3),dtype=np.uint8)
  a[:h//2,:w//2]=[255,0,0];a[:h//2,w//2:]=[0,255,0];a[h//2:,:w//2]=[0,0,255];a[h//2:,w//2:]=[255,255,255]
  raw=root/f"{w}-{h}.rgb";raw.write_bytes(a.tobytes()*4)
  ff("-f","rawvideo","-pix_fmt","rgb24","-s",f"{w}x{h}","-r","4","-i",raw,"-an","-c:v","libx264rgb","-crf","0","-pix_fmt","rgb24",base)
 options=["-display_rotation",str(angle)]
 if flip:options+=["-display_vflip"]
 ff(*options,"-i",base,"-map","0:v:0","-c","copy",target)
 probe=json.loads(run(["/usr/bin/ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height:stream_side_data=rotation,displaymatrix","-of","json",str(target)]))["streams"][0]
 angles=[s["rotation"] for s in probe.get("side_data_list",[]) if "rotation" in s]
 declared=angles[0] if angles else 0
 expected_angle=(-declared)%360
 expected_shape=(w,h,3) if angle%180 else (h,w,3)
 stored=decode(target,True);displayed=decode(target,False)
 expected_length=w*h*3
 assert len(stored)==len(displayed)==expected_length
 try:
  with VideoFileClip(str(target),audio=False,**({"target_resolution":(expected_shape[1],expected_shape[0])} if explicit else {})) as c:
   frame=c.get_frame(0)
   return {"declared_rotation":declared,"moviepy_rotation":c.rotation,"rotation_matches":c.rotation%360==expected_angle,"rotation_presence_matches":bool(c.rotation%360)==bool(declared%360),
           "frame_shape":list(frame.shape),"expected_display_shape":list(expected_shape),"shape_matches":tuple(frame.shape)==expected_shape,
           "display_bytes_match":frame.tobytes()==displayed,"stored_bytes_match":frame.tobytes()==stored}
 except Exception as exc:return {"declared_rotation":declared,"error":type(exc).__name__}
def main():
 with tempfile.TemporaryDirectory() as d:
  root=Path(d);rows={}
  for w,h in ((64,48),(48,64),(64,64)):
   for angle in (0,90,180,270):
    for flip in (False,True):
     rows[f"{w}:{h}:{angle}:{flip}"]=trial(root,w,h,angle,flip)
 vals=list(rows.values())
 counts={k:sum(v.get(k,False) for v in vals) for k in ("rotation_presence_matches","shape_matches","display_bytes_match")}
 counts["unavailable"]=sum("error" in v for v in vals)
 print(json.dumps({"moviepy_module":moviepy.__version__,"moviepy_distribution":importlib.metadata.version("moviepy"),
   "ffmpeg_route":kind,"explicit_display_size":explicit,"cases":len(rows),"counts":counts},sort_keys=True,indent=2))
if __name__=="__main__":main()
