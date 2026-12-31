"""Compare two independently implemented BWF-origin readers on authored PCM."""
import argparse,hashlib,json,struct,subprocess,sys,tempfile
from pathlib import Path

def fixture(origin,version=1,rate=96000):
    def chunk(kind,data):return kind+struct.pack("<I",len(data))+data+b"\0"*(len(data)%2)
    fmt=chunk(b"fmt ",struct.pack("<HHIIHH",1,1,rate,rate*2,2,16))
    data=chunk(b"data",struct.pack("<4h",0,1,2,3));bext=b""
    if origin is not None:
        blob=bytearray(602);struct.pack_into("<QH",blob,338,origin,version);bext=chunk(b"bext",blob)
    body=b"WAVE"+fmt+bext+data;return b"RIFF"+struct.pack("<I",len(body))+body

def run(onset_source):
    source=Path(onset_source).resolve()
    cad=Path(__file__).resolve().parent
    cases=[]
    with tempfile.TemporaryDirectory(prefix="BWF two readers ") as td:
        a,b=Path(td)/"approved.wav",Path(td)/"delivered.wav"
        for origin in (0,2**32+11):
            raw=fixture(origin);a.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            for mode,candidate,expected in (
                ("exact",raw,0),("shift",fixture(origin+1),1),
                ("absent",fixture(None),1),("different_rate",fixture(origin,rate=48000),1),
                ("unsupported_version",fixture(origin,version=3),2),("short",raw[:-1],2)):
                b.write_bytes(candidate)
                results=[]
                for root,name in ((cad,"bwf_origin_review.py"),(source,"wave_bwf_origin_receipt.py")):
                    p=subprocess.run([sys.executable,"-S","-B",name,str(a),str(b),"--require-approved-sha256",pin],cwd=root,capture_output=True,timeout=15)
                    if p.returncode!=expected:raise ValueError("reader disagreement")
                    results.append(p.returncode)
                cases.append({"origin":origin,"case":mode,"cadence_exit":results[0],"onset_exit":results[1]})
            assert a.read_bytes()==raw
    return {"cases":cases,"checks":len(cases)*2,"originals_unchanged":True}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--onset-source",type=Path,required=True);a=p.parse_args();print(json.dumps(run(a.onset_source),sort_keys=True,indent=2))
