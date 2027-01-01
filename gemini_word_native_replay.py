"""Pinned official Gemini CLI, fictional loopback response, no paid API."""
import hashlib,json,os,subprocess,sys,tempfile,threading,wave
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parent
PIN="52a4f0df119bcd2afaac98d6ab68e8dc80b191e0366332522938c871ff234acf"

def digest(b):return hashlib.sha256(b).hexdigest()
def word(text,s,e,a,b,lang,speaker="speaker-a"):
    return dict(type="word_info",text=text,start_offset=s,end_offset=e,start_index=a,end_index=b,speaker=speaker,language_code=lang)
def response(mode):
    words=[word("你好","0.100s","0.400s",0,6,"zh"),word("world","0.500s","0.900s",7,12,"en"),word("!","0.900s","1.000s",12,13,"en")]
    if mode=="interior_timing":words[1]["start_offset"]="0.520000001s";words[1]["end_offset"]="0.870000002s"
    if mode=="language":words[1]["language_code"]="es"
    if mode=="speaker_control":words[1]["speaker"]="speaker-b";words[2]["speaker"]="speaker-b"
    return {"id":"synthetic","object":"interaction","model":"gemini-transcribe-1","status":"completed","steps":[{"type":"model_output","content":[{"type":"text","text":"你好 world!","annotations":words}]}]}

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        if urlsplit(self.path).path!="/v1beta/interactions":
            self.send_error(404);return
        raw=self.rfile.read(int(self.headers["Content-Length"]))
        request=json.loads(raw);self.server.requests.append({k:request.get(k) for k in ("model","store","stream","generation_config")})
        body=self.server.body;self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)

def run(binary):
    binary=Path(binary).resolve();assert digest(binary.read_bytes())==PIN
    rows=[]
    with tempfile.TemporaryDirectory(prefix="word-ledger-demo-") as td:
        d=Path(td);media=d/"silence.wav"
        with wave.open(str(media),"wb") as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b"\0"*32000)
        for mode in ("baseline","interior_timing","language","speaker_control"):
            raw=json.dumps(response(mode),ensure_ascii=True,separators=(",",":")).encode()
            src=d/"saved.json";src.write_bytes(raw);out=d/"segments.json"
            with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
                server.body=raw;server.requests=[]
                t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
                try:
                    env={"PATH":os.environ["PATH"],"HOME":str(d),"XDG_CONFIG_HOME":str(d),"GEMINI_API_KEY":"offline-fixture","NO_PROXY":"127.0.0.1,localhost","LANG":"C.UTF-8"}
                    p=subprocess.run([str(binary),"transcribe","-i",str(media),"--format","json","--out",str(out),"--server-url",f"http://127.0.0.1:{server.server_port}"],env=env,capture_output=True,timeout=15)
                    assert p.returncode==0 and len(server.requests)==1,(mode,p.stderr)
                    assert server.requests[0]["model"]=="gemini-transcribe-1" and server.requests[0]["store"] is False
                    art=json.loads(out.read_bytes())
                finally:server.shutdown();t.join()
            q=subprocess.run([sys.executable,"-S","-B",str(ROOT/"gemini_word_annotations.py"),str(src),"--require-source-sha256",digest(raw)],capture_output=True,timeout=10)
            assert q.returncode==0,q.stderr
            ledger=json.loads(q.stdout);assert ledger["word_count"]==3 and src.read_bytes()==raw
            out.unlink()
            rows.append({"mode":mode,"segments":art["segments"],"ledger":ledger["words"],"request":server.requests[0]})
    assert rows[0]["segments"]==rows[1]["segments"]==rows[2]["segments"]
    assert rows[0]["ledger"]!=rows[1]["ledger"] and rows[0]["ledger"]!=rows[2]["ledger"]
    assert len(rows[3]["segments"])==2
    return {"cli_binary_sha256":PIN,"native_calls":4,"ledger_calls":4,"fixture_scope":"fictional responses on loopback; silence only; no real transcription","records":rows}

if __name__=="__main__":print(json.dumps(run(sys.argv[1]),sort_keys=True,separators=(",",":")))
