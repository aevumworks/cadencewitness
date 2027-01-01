import importlib.util,io,itertools,json,re,hashlib,subprocess,shutil,tempfile
from pathlib import Path
from subtitle_timeline_receipt import review
import sys
source=Path(sys.argv[1]);raw=source.read_bytes();assert hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()=="79658fc751882c54fd1fe0dc015281ee19cdbecb"
spec=importlib.util.spec_from_file_location("native_utils",source)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
def ms(s):
 p=s.replace(',','.').split(':');sec,milli=p[-1].split('.');return (int(sec)+60*int(p[-2])+(3600*int(p[-3]) if len(p)==3 else 0))*1000+int(milli)
rows=[]
families={"gap":[(0,.30),(.43,.8),(1.0,1.3)],
          "touch":[(0,.3),(.3,.8),(.8,1.3)],
          "overlap":[(0,.4),(.32,.8),(.74,1.2)],
          "contained":[(0,.5),(.1,.2),(.6,.9)],
          "submillisecond":[(0,.0004),(.0004,.25),(.25,.3004)],
          "ordinary":[(.1,.3),(.35,.6),(.7,1.0)]}
for (name,times),writer,highlight in itertools.product(families.items(),[mod.WriteSRT,mod.WriteVTT],[False,True]):
 words=[dict(word=w,start=a,end=b) for w,(a,b) in zip(("Orbit"," sample"," text"),times)]
 result=dict(segments=[dict(start=times[0][0],end=times[-1][-1],text="Orbit sample text",words=words)])
 stream=io.StringIO();writer(".").write_result(result,stream,options={"highlight_words":highlight})
 content=stream.getvalue();pairs=[(ms(a),ms(b)) for a,b in re.findall(r'^(\d+(?::\d+)+[.,]\d+) --> (\d+(?::\d+)+[.,]\d+)$',content,re.M)]
 row=dict(family=name,format=writer.extension,highlight=highlight,cues=len(pairs),backwards=sum(b<a for a,b in pairs),zero=sum(b==a for a,b in pairs),pairs=pairs,timeline=review(content.encode(),writer.extension))
 if shutil.which("ffprobe"):
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)/("test."+writer.extension);f.write_text(content,encoding="utf8")
   p=subprocess.run(["ffprobe","-v","error","-show_packets","-select_streams","s:0","-show_entries","packet=pts,duration","-of","json",str(f)],capture_output=True,text=True)
   row["ffprobe_exit"]=p.returncode
   if not p.returncode:row["ffprobe_packets"]=len(json.loads(p.stdout).get("packets",[]))
 rows.append(row)
print(json.dumps(rows,sort_keys=True,indent=2))
