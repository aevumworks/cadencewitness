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

## A mono array can have twice the intended sample count

[MoviePy #2597](https://github.com/Zulko/moviepy/issues/2597) describes
slowed mono audio from an Nx1 array. We generated diagnostic integer PCM
ramps, not speech or music, and wrote lossless WAV using the actual MoviePy
2.2.1 distribution (its module reports 2.1.2) and the exact public source
`211e4b15f6ce4f34a6a9efbfff40590e43a68f77` (module reports 2.2.1).
Both used NumPy 2.3.5 and system FFmpeg 7.1.6.

For each route, three sample counts, three sample rates, two writer buffer
sizes and mono/stereo inputs give 36 native exports and 36 independent
explicit-channel callback controls. Every native mono export had twice
the intended frame count and each original sample repeated exactly twice
at the same sample rate. All 18 native stereo exports matched, and every
explicit-channel callback export matched the independent PCM WAV reference.
This is an observed lossless WAV boundary, not a perceptual claim about
the report's MP3/TTS example.

To check the intended PCM WAV against a delivered PCM WAV:

```sh
python -S -B audio_channel_receipt.py approved.wav delivered.wav --wav-pcm16 --require-reference-sha256 SHA256
```

This optional mode uses only Python's local WAV reader and approves the
reference file by SHA-256. It checks declared sample rate, channel count,
frame count and exact ordered 16-bit sample bytes. The bounded diagnostic
`exact_mono_sample_repeat` identifies same-rate mono outputs whose count
is twice the reference and whose consecutive sample pairs exactly equal
the original sample. It does not modify, resample or re-export audio.

Limits: ordinary PCM16 mono/stereo WAV, up to 96 kHz, 60 seconds and
64 MiB per input. Rejects incomplete samples, unsupported formats and
missing reference approval. This checks selected PCM data, not other RIFF
chunks, timestamps, loudness, artistic quality or arbitrary WAV validity.
The existing default stereo FLAC mode and result shape are unchanged.

Native replay:

```sh
python -m pip install moviepy==2.2.1 numpy==2.3.5
FFMPEG_BINARY=ffmpeg-imageio python -B moviepy_mono_audio_replay.py
```

The JSON reports contain no audio. CI compares the actual frame and
channel observations with the recorded fixture verdicts.

For a dependency-free complete local trial, run `python -S -B try_wav_delivery.py`. It uses only invented PCM data, runs the actual acceptance CLI eight times and checks all exit codes. The unchanged reference passes, four changed deliveries are rejected and three unavailable/invalid controls are refused. See `try-wav-delivery-observed.json`.

A complementary [WAV speaker-layout receipt](WAV-LAYOUT-RECEIPT.md) verifies the explicitly declared multichannel positions even when FFmpeg decodes identical ordered PCM payloads.
