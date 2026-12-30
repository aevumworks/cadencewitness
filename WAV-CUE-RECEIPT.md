# Exact audio samples, missing edit markers

WAV cue offsets can mark editing points in a PCM recording. A stream-copy
conversion can preserve every sample, sample rate and duration while
discarding those positions. Six actual FFmpeg 7.1.6 local conversions
of original synthetic diagnostic pulses (three sample rates, with and
without metadata mapping) preserved all PCM bytes but lost both explicit
cue IDs. The source was not changed. The marker check is separate from
audio fidelity: it does not claim that FFmpeg promises to preserve
arbitrary RIFF chunks.

```sh
python -S -B wav_cue_receipt.py approved.wav received.wav --require-approved-sha256 APPROVED_SHA256
```

The approved source digest must be independently retained. Exit 0 means
the selected cue roster and exact samples agree; 1 means a mismatch;
2 means unavailable or unsupported evidence. The checker joins cue IDs,
compares the stored position and direct sample offset, and checks both
channel/rate/frame count and raw PCM payload. Duplicate IDs, out-of-range
offsets and ambiguous chunk structures are refused.

Scope: conventional RIFF WAVE, up to 64 MiB, ordinary mono/stereo PCM16,
one data chunk with direct sample offsets, at most 1,024 cues. It does
not compare cue labels or playlist/loop semantics, reconstruct missing
markers, infer time from audio, or modify files. A reference with no cue
is unavailable rather than a successful marker check.

```sh
python -B -m unittest test_wav_cue_receipt -v
```

The native test uses FFmpeg; the pure test can run without it.
