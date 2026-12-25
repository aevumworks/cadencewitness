# Both approved audio tracks can survive with the wrong default role

A lossless remux may preserve every decoded audio sample and still
select a different track by default. This controlled experiment uses
two one-second numerical test signals (not dialogue or music) as
stand-ins for two independently approved language tracks.

Run with FFmpeg and ffprobe installed:

```sh
python audio_role_replay.py
```

FFmpeg 7.1.6 produced the following results in two identical runs.
Each signal is mono, 48 kHz, 16-bit decoded PCM from FLAC. The script
matches exact decoded SHA-256 sample digests against the two distinct
approved signals, then compares language and default declarations.

| Remux | Approved identities | Declared roles | FFmpeg automatic audio selection |
| --- | --- | --- | --- |
| Unchanged | both, original order | match | original English-tagged signal |
| Reordered | both, reversed order | match | original English-tagged signal |
| Default flipped | both, original order | differ | original Japanese-tagged signal |
| Language flipped | both, original order | differ | original English-tagged signal |
| Duplicate | ambiguous/missing identity | unverified | ambiguous |

The default-flipped case preserves both decoded tracks in their
original order. Only the flags change. Nevertheless, FFmpeg's
automatic audio selection (no explicit audio map) switches from
the first approved signal to the other. This is a real tool selection
result, **not a guarantee of every player or platform's behavior**.
The language strings are fictional external labels, not inferred
languages. Reordering by itself need not change track roles.

This fixture is not a general-purpose audio-language matcher: it is
limited to two distinct lossless synthetic mono signals and compares
sample bytes, not timestamps, actual dialogue language, loudness or
perceptual quality. It creates only temporary files. See also the
[independent subtitle role receipt](SUBTITLE-ROLE-REPLAY.md) and
[stereo channel-order receipt](AUDIO-CHANNEL-REPLAY.md).

```sh
python -m unittest test_audio_role_replay -v
```
