"""Self-contained local PCM handoff demo with an independent existing WAV receipt."""
import asyncio
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import wave
from staged_pcm_wav import staged_pcm_wav

ROOT=Path(__file__).resolve().parent
OLD=struct.pack("<3h",5,6,7)
NEW=struct.pack("<4h",0,1,-1,2)
def sha(raw):return hashlib.sha256(raw).hexdigest()

def wav(path,data):
    with wave.open(str(path),"wb") as w:
        w.setparams((1,2,24000,0,"NONE","not compressed"));w.writeframes(data)

async def canceled(path):
    ready=asyncio.Event()
    async def produce():
        with staged_pcm_wav(path) as sink:
            sink.write(NEW[:4]);ready.set()
            await asyncio.Event().wait()
    task=asyncio.create_task(produce())
    await ready.wait();task.cancel()
    await task

def run():
    results=[]
    with TemporaryDirectory(prefix="流式交付 trial ") as td:
        root=Path(td);prior=root/"approved previous.wav";new=root/"approved new.wav"
        wav(prior,OLD);wav(new,NEW)
        specs=[("direct_partial",True,False,1),
               ("split_success",True,True,0),
               ("cancel_existing",True,False,0),
               ("cancel_absent",False,False,2),
               ("producer_close_failed",True,False,0),
               ("odd_bytes",True,False,0),
               ("missing_terminal",True,False,0),
               ("empty_terminal",True,False,0),
               ("replace_failed",True,False,0),
               ("oversize",True,False,0)]
        pins={p:sha(p.read_bytes()) for p in (prior,new)}
        for label,existing,success,expected_exit in specs:
            d=root/label;d.mkdir();dest=d/"audio output.wav"
            if existing:dest.write_bytes(prior.read_bytes())
            error=False
            try:
                if label=="direct_partial":
                    # Explicit synthetic comparison, not the official example.
                    wav(dest,NEW[:4]);raise RuntimeError("aborted synthetic producer")
                elif label in ("cancel_existing","cancel_absent"):
                    asyncio.run(canceled(dest))
                elif label=="replace_failed":
                    with patch("staged_pcm_wav.os.replace",side_effect=OSError("synthetic replace failure")):
                        with staged_pcm_wav(dest) as s:s.write(NEW);s.complete("completed")
                else:
                    with staged_pcm_wav(dest,max_bytes=2 if label=="oversize" else 100) as s:
                        if label=="split_success":s.write(NEW[:1]);s.write(NEW[1:]);s.complete("completed")
                        elif label=="producer_close_failed":s.write(NEW);s.complete("completed");raise RuntimeError("producer close failed")
                        elif label=="odd_bytes":s.write(NEW[:3]);s.complete("completed")
                        elif label=="missing_terminal":s.write(NEW)
                        elif label=="empty_terminal":s.complete("completed")
                        elif label=="oversize":s.write(NEW)
            except (Exception,asyncio.CancelledError):error=True
            ref=new if success else prior
            q=subprocess.run([sys.executable,"-S","-B",str(ROOT/"audio_channel_receipt.py"),
                              str(ref),str(dest),"--wav-pcm16","--require-reference-sha256",pins[ref]],
                             capture_output=True,timeout=15)
            if q.returncode!=expected_exit or error==success:raise ValueError("unexpected local delivery state")
            retained=dest.exists() and dest.read_bytes()==prior.read_bytes()
            no_temp=all(p==dest for p in d.iterdir())
            if not no_temp or retained!=(existing and not success and label!="direct_partial"):
                raise ValueError("wrong prior file or staging residue")
            results.append({"case":label,"producer_success":not error,"receipt_exit":q.returncode,
                            "prior_retained":retained,"destination_exists":dest.exists(),"temporary_files_removed":no_temp})
        if any(sha(path.read_bytes())!=pin for path,pin in pins.items()):raise ValueError("reference changed")
    return {"trial_ok":True,"case_count":len(results),"input_references_unchanged":True,"api_called":False,"cases":results}

if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
