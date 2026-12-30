"""Actual WAV export of non-musical diagnostic PCM samples."""
import os,json, tempfile, wave, struct,hashlib,importlib.metadata
from pathlib import Path
import numpy as np
os.environ.setdefault("FFMPEG_BINARY","/usr/bin/ffmpeg")
import moviepy
from moviepy import AudioArrayClip,AudioClip
from audio_channel_receipt import compare_wav

def read(path):
 with wave.open(str(path),"rb") as f:
  n=f.getnframes();ch=f.getnchannels();fps=f.getframerate();w=f.getsampwidth();raw=f.readframes(n)
 return (n,ch,fps,w,raw)
def source(n,ch):
 a=((np.arange(n,dtype=np.int32)*127)%4093-2046).astype("<i2")
 if ch==1:return a.reshape(-1,1)
 return np.column_stack((a,-a)).astype("<i2")
def trial(root,n,ch,fps,buffer,kind):
 raw=source(n,ch)
 data=raw.astype(np.float64)/32768.0
 path=root/f"{n}-{ch}-{fps}-{buffer}-{kind}.wav"
 reference=root/f"{n}-{ch}-{fps}-{buffer}-{kind}-reference.wav"
 with wave.open(str(reference),"wb") as f:
  f.setparams((ch,2,fps,0,"NONE","not compressed"));f.writeframes(raw.tobytes())
 pin=hashlib.sha256(reference.read_bytes()).hexdigest()
 if kind=="native":clip=AudioArrayClip(data,fps=fps)
 else:
  def frame(t):
   indexes=np.round(np.asarray(t)*fps).astype(np.int64)
   if indexes.ndim==0:
    i=int(indexes)
    return data[i] if 0<=i<len(data) else np.zeros(ch)
   out=np.zeros((len(indexes),ch))
   valid=(indexes>=0)&(indexes<len(data));out[valid]=data[indexes[valid]]
   return out
  clip=AudioClip(frame,duration=n/fps,fps=fps)
 vec=clip.get_frame(np.array([0.,1/fps,2/fps]))
 clip.write_audiofile(str(path),fps=fps,nbytes=2,buffersize=buffer,codec="pcm_s16le",logger=None)
 actual_n,actual_ch,actual_fps,actual_w,actual_raw=read(path)
 sample_match=actual_raw==raw.tobytes()
 repeated=actual_raw==np.repeat(raw,2,axis=0).astype("<i2").tobytes() if ch==1 else False
 receipt=compare_wav(reference,path,pin)
 assert receipt["matched"]==((actual_n,actual_ch,actual_fps,actual_w)==(n,ch,fps,2) and sample_match)
 assert receipt["exact_mono_sample_repeat"]==repeated
 return {"receipt_matched":receipt["matched"],"receipt_mono_repeat":receipt["exact_mono_sample_repeat"],"frames":actual_n,"channels":actual_ch,"rate":actual_fps,"width":actual_w,"vector_shape":list(vec.shape),
         "matched":(actual_n,actual_ch,actual_fps,actual_w)==(n,ch,fps,2) and sample_match,"duplicated_mono_samples":repeated}
def main():
 results={}
 with tempfile.TemporaryDirectory() as d:
  root=Path(d)
  for n in (320,1024,4096):
   for ch in (1,2):
    for fps in (8000,16000,24000):
     for buffer in (127,1024):
      key=f"{n}:{ch}:{fps}:{buffer}"
      results[key]={k:trial(root,n,ch,fps,buffer,k) for k in ("native","control")}
 print(json.dumps({"moviepy_module":moviepy.__version__,"moviepy_distribution":importlib.metadata.version("moviepy"),"numpy":np.__version__,"cases":results},sort_keys=True,indent=2))
if __name__=="__main__":main()
