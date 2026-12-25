# Identical picture and audio bytes can land at different video times

A separate decoded-content check for each track cannot establish
a cross-track timing relationship. A remux can preserve both
streams' sample bytes while shifting where one track lands.

```sh
python av_anchor_replay.py
```

The script makes a three-second synthetic portrait grayscale video,
64 x 96 pixels at 25 frames/s, with white frames at zero-indexed
frames 10, 30 and 50. Its separate 48 kHz stereo PCM fixture
contains single numerical pulses at corresponding sample indices.
There is no music, speech, or existing video. It encodes FFV1 and
muxes the video with PCM audio into Matroska using actual FFmpeg.
The [FFmpeg documentation](https://ffmpeg.org/ffmpeg.html) describes
input timestamp offsets; this experiment verifies resulting files
rather than assuming that a muxer preserves the requested offsets.

The replay independently detects white frames in decoded raw gray
frames and pulse onsets in decoded interleaved audio. The picture
anchor is its decoded frame timestamp. The pulse anchor uses its
decoded audio frame timestamp plus the exact within-frame sample
offset, not the position in a flattened audio stream alone.
Audio packetization is set to 480 samples, which is 10 ms at 48 kHz
and aligns with the observed Matroska millisecond clock.

Actual FFmpeg/ffprobe 7.1.6, CPython 3.12.16:

| Fixture | Picture anchors (ms) | Pulse anchors (ms) | Audio minus picture (ms) |
|---|---|---|---|
| Approved | 400, 1200, 2000 | 400, 1200, 2000 | 0, 0, 0 |
| Audio +200 ms | 400, 1200, 2000 | 600, 1400, 2200 | 200, 200, 200 |
| Both +200 ms | 600, 1400, 2200 | 600, 1400, 2200 | 0, 0, 0 |

All three decode to exactly 75 video frames and 144,000 audio
samples per channel. Complete decoded video byte digests and
complete decoded audio byte digests are identical across all
three. Two runs produced identical JSON; checked assertions pass.
The common shift preserves the relationship but changes absolute
start time. A delivery contract may need both relative and
absolute timing checks.

This is a lossless synthetic replay on one muxer/toolchain,
not a player, AAC priming, edit list, timestamp jitter or
lip-sync detection study. A real delivery needs independently
approved corresponding anchors and an appropriate tolerance,
rather than treating container timestamps alone as audible
placement. No general claim about platform transcodes is made.

## Matching endpoints do not guarantee matching intermediate anchors

The replay now adds a fourth actual fixture, with the video
timestamps changed over a bounded triangular interval using
FFmpeg setpts at a 1 ms encoder time base. The shift is zero
at 400 ms and 2000 ms and rises to +200 ms at 1200 ms.
The monotonically increasing decoded frame timestamps
are asserted; the FFV1 pixels are not altered.

| Fixture | Picture anchors (ms) | Pulse anchors (ms) | Audio minus picture (ms) |
|---|---|---|---|
| Middle picture late | 400, 1400, 2000 | 400, 1200, 2000 | 0, -200, 0 |

The fourth file also decodes to 75 video frames and 144,000
audio samples per channel. Both decoded content hashes match
the approved file. The first and last corresponding anchor
pairs match in absolute and relative time, but the middle
picture arrives 200 ms late relative to its pulse.
An endpoint-only check would accept this negative control.
Inspecting all independently approved anchors detects it.

The four-case replay repeated with identical output and the
additional exact assertions passed, including strictly
increasing video timestamps. It measures decoded frame
placement, not perceptual playback or how every player
schedules variable frame intervals.
