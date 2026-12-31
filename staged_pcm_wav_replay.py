"""Reproduce the pinned upstream example locally with mocked events; no SDK or service needed."""
import argparse
import asyncio
import base64
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import types
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock,patch
import wave
from staged_pcm_wav import staged_pcm_wav

PIN="bdde61c602a4f23fe8a3049da53f8a98f5d8bf6a4ab54e919091d423e818047a"
DATA=b"\x00\x00\x01\x00"

def delta(v):return NS(type="response.output_audio.delta",delta=base64.b64encode(v).decode())
def done(status="completed"):return NS(type="response.done",response=NS(status=status))
def specs():
    return [("complete",[delta(DATA),done()],False,True),
            ("split_sample",[delta(DATA[:1]),delta(DATA[1:]),done()],False,True),
            ("cancelled",[delta(DATA),done("cancelled")],False,False),
            ("failed",[delta(DATA),done("failed")],False,False),
            ("incomplete",[delta(DATA),done("incomplete")],False,False),
            ("no_audio",[done()],False,False),("closed",[delta(DATA)],False,False),
            ("server_error",[delta(DATA),NS(type="error")],False,False),
            ("invalid_base64",[delta(DATA),NS(type="response.output_audio.delta",delta="??"),done()],False,False),
            ("odd_sample",[delta(DATA[:3]),done()],False,False),
            ("task_cancel",[delta(DATA),asyncio.CancelledError()],False,False),
            ("close_failure",[delta(DATA),done()],True,False)]

class Connection:
    def __init__(self,events,exit_fail):
        self.events=events;self.exit_fail=exit_fail
        self.session=NS(update=AsyncMock())
        self.conversation=NS(item=NS(create=AsyncMock()));self.response=NS(create=AsyncMock())
    async def __aenter__(self):return self
    async def __aexit__(self,*args):
        if self.exit_fail:raise RuntimeError("mock close failure")
    async def __aiter__(self):
        for event in self.events:
            if isinstance(event,BaseException):raise event
            yield event

class Client:
    def __init__(self,c):self.realtime=NS(connect=lambda **kw:c)
    async def __aenter__(self):return self
    async def __aexit__(self,*args):return None

async def staged(path,connection):
    with staged_pcm_wav(path) as sink:
        async with connection:
            async for event in connection:
                if event.type=="error":raise RuntimeError("synthetic producer error")
                if event.type=="response.output_audio.delta":
                    sink.write(base64.b64decode(event.delta,validate=True))
                elif event.type=="response.done":
                    sink.complete(event.response.status);break

def prior_wave():
    b=io.BytesIO()
    with wave.open(b,"wb") as w:
        w.setparams((1,2,24000,0,"NONE","not compressed"));w.writeframes(b"\x05\x00"*3)
    return b.getvalue()

def run(source):
    with source.open("rb") as f:raw=f.read(65537)
    if hashlib.sha256(raw).hexdigest()!=PIN:raise ValueError("unexpected public example bytes")
    stub=types.ModuleType("openai");stub.AsyncOpenAI=lambda:None
    namespace={"__name__":"pinned_speech_example"}
    with patch.dict(sys.modules,{"openai":stub}):
        exec(compile(raw,str(source),"exec"),namespace)
    speak=namespace["speak"];results=[]
    for implementation in ("direct","staged"):
        for name,events,close_fail,success in specs():
            for existing in (False,True):
                with tempfile.TemporaryDirectory(prefix="语音 trial ") as td:
                    root=Path(td);dest=root/"speech output.wav";old=prior_wave()
                    if existing:dest.write_bytes(old)
                    connection=Connection(events,close_fail)
                    namespace["AsyncOpenAI"]=lambda:Client(connection)
                    try:
                        with contextlib.redirect_stdout(io.StringIO()):
                            asyncio.run(speak("synthetic test",dest) if implementation=="direct" else staged(dest,connection))
                        error=None
                    except (Exception,asyncio.CancelledError) as exc:error=type(exc).__name__
                    if success:
                        try:
                            with wave.open(str(dest),"rb") as w:
                                matched=(w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes(),w.readframes(2))==(1,2,24000,2,DATA) and error is None
                        except Exception:matched=False
                    else:
                        matched=(dest.read_bytes()==old if existing and dest.exists() else not dest.exists() and not existing) and error is not None
                    leftovers=len([p for p in root.iterdir() if p!=dest])
                    results.append({"implementation":implementation,"case":name,"prior_file":existing,
                                    "expected_commit":success,"matched":matched and not leftovers,"error":error,"leftovers":leftovers})
    return {"source_sha256":PIN,"api_called":False,"cases":results,
            "direct_pass":sum(x["matched"] for x in results if x["implementation"]=="direct"),
            "staged_pass":sum(x["matched"] for x in results if x["implementation"]=="staged")}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path);a=p.parse_args()
    result=run(a.source)
    if (result["direct_pass"],result["staged_pass"])!=(4,24):raise SystemExit("unexpected delivery outcomes")
    print(json.dumps(result,sort_keys=True))
