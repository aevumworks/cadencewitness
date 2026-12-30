# WAV samples and sampler loop records are different delivery properties

Interactive audio and effects may use a declared repeat region rather than
repeat the entire file. RIFF's [1994 multimedia data standards update](https://www.mmsp.ece.mcgill.ca/Documents/AudioFormats/WAVE/Docs/RIFFNEW.pdf)
describes the sampler chunk and loop records. A file with identical PCM
can still lose that declaration.

FFmpeg 7.1.6 stream-copy trials use synthetic non-musical diagnostic impulses
at 8, 16 and 48 kHz with ordinary mono PCM16 and a declared loop. Both default
metadata handling and explicit metadata mapping preserve sample bytes, but
drop the sampler loop records. This is observed conversion behavior, not a
claim that FFmpeg promises to copy arbitrary RIFF chunks.

```sh
python -S -B wav_loop_receipt.py approved.wav received.wav --require-approved-sha256 APPROVED_SHA256
python -B -m unittest test_wav_loop_receipt -v
```

Exit 0 is exact agreement of sample shape, PCM bytes and ordered sampler
loop records. Exit 1 indicates a difference; exit 2 means evidence is
unavailable or outside scope. Retain the approved reference digest separately.
The bounded reader covers ordinary mono/stereo PCM16, one data chunk,
up to 1024 loop records of defined types, valid inclusive sample boundaries,
and no sampler-specific payload. A reference without explicit loops is not
an accepted loop contract. This checks raw stored loop IDs, direction, start,
end, fractional value and repetition count, not associated cue text,
pitch tuning, other sampler header values, seamlessness or player behavior.
It reads only local files and never changes them.
