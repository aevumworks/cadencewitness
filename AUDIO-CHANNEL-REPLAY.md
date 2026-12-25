# A matching mono mix can hide a reversed stereo delivery

A video editor may compare a downmixed waveform while checking audio
delivery, yet the downmix discards the distinction between left and
right. Even comparing a set of channel hashes without their positions
does not establish channel routing.

Run against installed FFmpeg and ffprobe:

```sh
python audio_channel_replay.py
```

The replay generates one second of numerical stereo test pulses, at
48 kHz and 16 bits per sample, in a temporary WAV. It encodes three
lossless FLAC files with real FFmpeg: unchanged, swapped channels
and duplicated left channel. It then decodes the files and compares
their FFprobe metadata, exact symmetric mono mix bytes, ordered
interleaved sample bytes, and per-channel sample bytes. No speech,
music, existing recording, or remote service is used.

Observed using FFmpeg/ffprobe 7.1.6 and CPython 3.12.16; two runs
produced identical JSON.

| Output | First nonzero sample L / R | Selected metadata match | Mono digest match | Ordered stereo digest match |
|---|---|---|---|---|
| Unchanged | 4800 / 24000 | yes | yes | yes |
| Swapped | 24000 / 4800 | yes | yes | no |
| Duplicate left | 4800 / 4800 | yes | no | no |

All three decoded to 48,000 samples per channel. The selected stream
metadata was identical: FLAC, 48 kHz, stereo, two channels, duration
48,000 ticks in time base 1/48,000. The swap even preserves the
unordered pair of individual channel hashes. The symmetric mono mix
was byte-identical for the swap. Exact channel-order comparison
detects that difference.

This establishes a narrow lossless-delivery failure mode. It does not
claim that every mix, loudness measurement, mono conversion, lossy
codec or audio player behaves identically. For intentional routing
changes, use an independently approved channel mapping; for lossy
deliveries, use appropriate perceptual and timing tolerances rather
than demanding byte equality.
