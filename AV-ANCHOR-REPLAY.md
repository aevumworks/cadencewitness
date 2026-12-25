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
