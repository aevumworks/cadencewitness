"""Publish a streamed PCM16 WAV only when completion is explicit and the caller exits normally."""
from contextlib import contextmanager
import os
from pathlib import Path
import tempfile
import wave

class _Writer:
    def __init__(self,output,channels,max_bytes):
        self._output=output;self._frame_bytes=channels*2;self._max_bytes=max_bytes
        self._count=0;self._complete=False;self._failed=False

    def write(self,data):
        if self._complete or self._failed:
            self._failed=True
            raise RuntimeError("stream already finished or failed")
        try:
            if type(data) is not bytes:raise TypeError("PCM16 bytes required")
            if self._count+len(data)>self._max_bytes:raise ValueError("PCM size limit")
            self._output.writeframesraw(data)
            self._count+=len(data)
        except BaseException:
            self._failed=True
            raise

    def complete(self,status):
        if self._complete or self._failed:
            self._failed=True
            raise RuntimeError("stream already finished or failed")
        if type(status) is not str or status!="completed" or not self._count or self._count%self._frame_bytes:
            self._failed=True
            raise ValueError("nonempty aligned completed PCM stream required")
        self._complete=True

    def _require_completed(self):
        if self._failed or not self._complete:raise RuntimeError("PCM stream was not completed")

@contextmanager
def staged_pcm_wav(destination,*,rate=24000,channels=1,max_bytes=256*1024*1024):
    """Yield a PCM sink. Nest the producer context inside this context.

    Call complete("completed") only after a genuine terminal success. The
    destination is replaced after both normal context exit and WAV closure.
    No fsync/power-loss, multi-writer, or external stream identity guarantee.
    """
    if (type(rate) is not int or not 1<=rate<=384000 or type(channels) is not int or not 1<=channels<=8
        or type(max_bytes) is not int or not 1<=max_bytes<=0xFFFFFFFF-36):
        raise ValueError("bounded PCM16 format and size limit required")
    path=Path(destination)
    # A same-directory temporary file preserves the original destination while
    # the producer, including its close operation, can still fail.
    staged=None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent,prefix=".pcm-stage-",suffix=".wav",delete=False) as temporary:
            staged=Path(temporary.name)
            with wave.open(temporary,"wb") as output:
                output.setparams((channels,2,rate,0,"NONE","not compressed"))
                sink=_Writer(output,channels,max_bytes)
                yield sink
                sink._require_completed()
        os.replace(staged,path)
    finally:
        if staged is not None:staged.unlink(missing_ok=True)
