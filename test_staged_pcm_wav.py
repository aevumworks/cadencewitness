import asyncio
import base64
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
import wave
from staged_pcm_wav import staged_pcm_wav

DATA=b"\x00\x00\x01\x00"

def old_wav():
    from io import BytesIO
    out=BytesIO()
    with wave.open(out,"wb") as w:
        w.setparams((1,2,24000,0,"NONE","not compressed"));w.writeframes(b"\x05\x00"*3)
    return out.getvalue()

async def events(path,case):
    with staged_pcm_wav(path) as sink:
        if case=="complete":sink.write(DATA);sink.complete("completed")
        elif case=="split_sample":sink.write(DATA[:1]);sink.write(DATA[1:]);sink.complete("completed")
        elif case in ("cancelled","failed","incomplete"):sink.write(DATA);sink.complete(case)
        elif case=="no_audio":sink.complete("completed")
        elif case=="closed":sink.write(DATA)
        elif case=="server_error":sink.write(DATA);raise RuntimeError("synthetic error")
        elif case=="invalid_base64":sink.write(DATA);sink.write(base64.b64decode("??",validate=True))
        elif case=="odd_sample":sink.write(DATA[:3]);sink.complete("completed")
        elif case=="task_cancel":sink.write(DATA);raise asyncio.CancelledError()
        elif case=="close_failure":sink.write(DATA);sink.complete("completed");raise RuntimeError("synthetic close failure")

CASES=("complete","split_sample","cancelled","failed","incomplete","no_audio","closed",
       "server_error","invalid_base64","odd_sample","task_cancel","close_failure")

class StagedWavTests(unittest.TestCase):
    def test_terminal_matrix(self):
        for case in CASES:
            for existing in (False,True):
                with self.subTest(case=case,existing=existing),tempfile.TemporaryDirectory(prefix="音频 temp ") as td:
                    d=Path(td);dest=d/"speech output.wav";old=old_wav()
                    if existing:dest.write_bytes(old)
                    if case in ("complete","split_sample"):
                        asyncio.run(events(dest,case))
                        with wave.open(str(dest),"rb") as w:
                            self.assertEqual((w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes()),(1,2,24000,2))
                            self.assertEqual(w.readframes(2),DATA)
                    else:
                        with self.assertRaises((Exception,asyncio.CancelledError)):asyncio.run(events(dest,case))
                        if existing:self.assertEqual(dest.read_bytes(),old)
                        else:self.assertFalse(dest.exists())
                    self.assertEqual([p for p in d.iterdir() if p!=dest],[])
    def test_old_visible_until_successful_exit(self):
        with tempfile.TemporaryDirectory() as td:
            dest=Path(td)/"out.wav";old=old_wav();dest.write_bytes(old)
            with staged_pcm_wav(dest) as s:
                s.write(DATA);self.assertEqual(dest.read_bytes(),old)
                s.complete("completed");self.assertEqual(dest.read_bytes(),old)
            self.assertNotEqual(dest.read_bytes(),old)
    def test_replace_failure_and_cleanup(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);dest=d/"out.wav";old=old_wav();dest.write_bytes(old)
            with patch("staged_pcm_wav.os.replace",side_effect=OSError("synthetic replacement failure")):
                with self.assertRaises(OSError):
                    with staged_pcm_wav(dest) as s:s.write(DATA);s.complete("completed")
            self.assertEqual(dest.read_bytes(),old);self.assertEqual(list(d.iterdir()),[dest])
    def test_limit_and_failed_write_cannot_commit(self):
        with tempfile.TemporaryDirectory() as td:
            dest=Path(td)/"out.wav"
            with self.assertRaises(RuntimeError):
                with staged_pcm_wav(dest,max_bytes=2) as s:
                    with self.assertRaises(ValueError):s.write(DATA)
                    with self.assertRaises(RuntimeError):s.complete("completed")
            self.assertFalse(dest.exists());self.assertEqual(list(Path(td).iterdir()),[])
    def test_stereo_alignment(self):
        with tempfile.TemporaryDirectory() as td:
            dest=Path(td)/"out.wav"
            with staged_pcm_wav(dest,channels=2) as s:s.write(DATA[:2]);s.write(DATA[2:]);s.complete("completed")
            with wave.open(str(dest),"rb") as w:self.assertEqual((w.getnchannels(),w.getnframes(),w.readframes(1)),(2,1,DATA))
    def test_invalid_format_and_missing_completion(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);dest=d/"out.wav"
            for kw in ({"rate":True},{"channels":0},{"max_bytes":0}):
                with self.assertRaises(ValueError):
                    with staged_pcm_wav(dest,**kw):pass
            self.assertEqual(list(d.iterdir()),[])
    def test_real_task_cancellation_after_pcm(self):
        async def scenario(dest):
            ready=asyncio.Event()
            async def worker():
                with staged_pcm_wav(dest) as s:
                    s.write(DATA)
                    ready.set()
                    await asyncio.Event().wait()
            task=asyncio.create_task(worker())
            await ready.wait();task.cancel()
            with self.assertRaises(asyncio.CancelledError):await task
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);dest=d/"out.wav";old=old_wav();dest.write_bytes(old)
            asyncio.run(scenario(dest))
            self.assertEqual(dest.read_bytes(),old);self.assertEqual(list(d.iterdir()),[dest])
    def test_caught_post_complete_write_poisoned(self):
        with tempfile.TemporaryDirectory() as td:
            dest=Path(td)/"out.wav"
            with self.assertRaises(RuntimeError):
                with staged_pcm_wav(dest) as s:
                    s.write(DATA);s.complete("completed")
                    with self.assertRaises(RuntimeError):s.write(DATA)
            self.assertFalse(dest.exists())
if __name__=="__main__":unittest.main()
