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

## Compare a trusted lossless delivery

```sh
python audio_channel_receipt.py approved.flac delivered.flac
```

The supplemental receipt is intentionally limited to a single
16-bit stereo FLAC audio stream, with reported stereo layout, exact
sample count, up to 96 kHz and 60 seconds, and a local file at most
64 MiB. Other inputs return review-unavailable rather than being
silently resampled or downmixed. The decoder must return the exact
declared number of samples. Each channel is independently hashed
using its ordered low-byte and high-byte sample planes; the hashes
are not printed. The report identifies which channels differ, and
whether they exactly match the reference in reverse order.

Exit 0 means exact decoded samples and sample rate match, 1 means the
comparison found differences, and 2 means it could not perform the
review. The reference must be independently approved. This does
not validate timestamp placement in a video, audio loudness,
perceptual equivalence, or intentional editing decisions. No input
is modified or exported.

```sh
python -m unittest test_audio_channel_receipt test_audio_channel_replay -v
```

Actual tests encode and decode a re-encoding, reversed channels,
duplicate left channel, shortened audio, and a mono file. They also
verify that a missing input does not yield a successful receipt.
