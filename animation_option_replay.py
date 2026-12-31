from PIL import Image
import PIL,io,itertools,json,tempfile,hashlib,subprocess,sys
from pathlib import Path
from animation_option_preflight import preflight

def run():
 rows=[];surplus=[]
 fields={"GIF":["duration","disposal"],"PNG":["duration","disposal","blend"],"WEBP":["duration"],"AVIF":["duration"]}
 for fmt,n in itertools.product(fields,(3,5)):
  frames=[Image.new("RGBA",(16,16),((i*61)%256,(i*103)%256,(i*139)%256,255)) for i in range(n)]
  for field in fields[fmt]:
   value=100 if field=="duration" else (1 if fmt=="GIF" else 0)
   baseline=None
   for shape,opt in (("scalar",value),("empty",[]),("short",[value]*(n-1)),("exact",[value]*n),("long",[value]*n+[700 if field=="duration" else 2 if field=="disposal" else 1])):
    out=io.BytesIO();exception=None;observed=None
    ready=preflight({"format":fmt,"source_frames":n,"options":{field:opt}})["ready"]
    assert ready==(shape in ("scalar","exact"))
    try:
     frames[0].save(out,fmt,save_all=True,append_images=frames[1:],**{field:opt})
     if shape=="exact":baseline=out.getvalue()
     if shape=="long":
      same=baseline==out.getvalue();assert same
      surplus.append({"format":fmt,"field":field,"source_frames":n,"identical_bytes":same})
     out.seek(0)
     with Image.open(out) as im:observed=im.n_frames
    except Exception as exc:exception=type(exc).__name__
    rows.append({"format":fmt,"field":field,"source_frames":n,"shape":shape,"observed_frames":observed,"exception":exception,"preflight_ready":ready})
 return {"pillow":PIL.__version__,"rows":rows,"surplus_comparisons":surplus,"cli_controls":cli_controls()}

def cli_controls():
 results=[]
 with tempfile.TemporaryDirectory() as tmp:
  d=Path(tmp)
  for name,value,code in (("scalar",100,0),("exact",[100,200,300],0),("short",[100],1),("empty",[],1),("long",[100,200,300,400],1),("wrong_pin",100,2)):
   p=d/(name+".json");p.write_text(json.dumps({"format":"GIF","source_frames":3,"options":{"duration":value}}),encoding="utf8")
   pin=hashlib.sha256(p.read_bytes()).hexdigest()
   r=subprocess.run([sys.executable,str(Path(__file__).with_name("animation_option_preflight.py")),str(p),"--require-plan-sha256","0"*64 if name=="wrong_pin" else pin],capture_output=True,timeout=5)
   assert r.returncode==code,(name,r.stdout,r.stderr)
   assert hashlib.sha256(p.read_bytes()).hexdigest()==pin
   results.append({"case":name,"exit":code,"report":json.loads(r.stdout)})
 return results
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
