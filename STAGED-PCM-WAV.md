# Publish a streamed PCM WAV only after completion

A real-time producer can fail after emitting valid audio bytes. Opening the
final destination before the stream completes can destroy the user's last
good file even though the caller receives an error. A playable partial WAV
is not evidence of successful generation.

[OpenAI Python #4598](https://github.com/openai/openai-python/issues/4598)
reports this on the public Realtime speech example. We independently replayed
the pinned source at commit
[3b72e6a](https://github.com/openai/openai-python/blob/3b72e6a13e23e746405fd3fe0b30746cda2c5532/examples/realtime/speech.py)
against explicit mocked events, with no SDK or live service.

Two ordinary local-file conditions (destination absent/existing) and 12
events: success, split sample chunks, cancelled/failed/incomplete terminal,
no audio, early EOF, server error, invalid base64, odd final PCM byte count,
task cancellation and a connection-close failure after terminal success.
Of 24 direct-write trials, 4 preserve the required outcome. All 24 staged
writer trials satisfy the selected outcomes. The fixtures use invented
four-byte PCM and a previous valid WAV, solely for local delivery testing.

## Use the standard-library writer

```python
from staged_pcm_wav import staged_pcm_wav

# A genuinely authorized destination chosen by the caller.
# Nest the producer inside the staging context so its close can still fail
# before final replacement.

async def receive_pcm(path, producer):
    with staged_pcm_wav(path, rate=24000, channels=1) as sink:
        async with producer as stream:
            async for event in stream:
                if event.type == "pcm":
                    sink.write(event.data)  # PCM16 little-endian bytes
                elif event.type == "done":
                    sink.complete(event.status)
                    break
                elif event.type == "error":
                    raise RuntimeError("producer failed")
```

The caller verifies response identity and terminal status; this example uses
generic events, not a particular provider API. The helper accepts bounded
PCM16 bytes, validates aggregate frame alignment (split chunks are fine),
requires nonempty audio and explicit completed status, and publishes with a
same-directory replacement only after normal outer context exit and WAV file
closure. It cleans its own temporary file on failure. The previous
destination remains visible while the producer can still fail. A failed
write poisons the transaction even when its exception was caught.

Scope: an ordinary trusted local directory and a single caller/writer.
Replacement can fail and then the old file is preserved in the tested cases.
This is not an fsync/power-loss guarantee, a multiple-writer transaction,
a speech-quality check or a guarantee that the caller selected the right
response. No automatic retry or external access is implemented.

## One-command handoff trial (no package or upstream example needed)

Run `python -S -B try_staged_pcm_wav.py`. This synthetic comparison creates
separate approved prior/new WAVs from short integer test samples, runs ten
actual local delivery cases, and independently calls the existing
PCM receipt CLI. A direct-write fragment fails prior-file acceptance even
though it is a readable WAV; the new complete delivery passes against the
new reference; seven prior-file failure controls preserve the previous
reference (including true asyncio cancellation and simulated replace
failure), while a cancelled absent destination remains absent. Both
references stay byte-identical. This standalone trial does not execute
the upstream example or any real service.

## Reproduce

```sh
python -S -B -m unittest test_staged_pcm_wav -v
```

To run the 48-case comparison, download the exact linked public upstream
example yourself and pass its path to the offline replay:

```sh
python -S -B staged_pcm_wav_replay.py speech.py
```

The replay rejects other source bytes before executing the small reviewed
example with a stubbed provider module. It does not run arbitrary example
files, initiate a connection or overwrite any real file. Every output is
created in a temporary directory.
