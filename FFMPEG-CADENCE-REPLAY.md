# Same nominal output, different frame delivery

Run `python ffmpeg_cadence_replay.py` with FFmpeg and ffprobe installed
(including libx264). This produces four **silent synthetic** test files
in a temporary directory. It encodes the same 25 source pictures with
two timestamp schedules: constant 40 ms increments, or alternating 20
and 60 ms. Both end at 960 ms. The script uses the existing decoded
frame/timestamp receipt, not a visual quality metric.

Observed with FFmpeg 7.1.6 (Debian 13u1), explicit encoder time base
1/1000, passthrough frame timing and no B-frames:

| Container / cadence | Reported avg_frame_rate | Reported frame count | Packets read | Frames decoded | Decoded gaps >50 ms |
| --- | --- | --- | ---: | ---: | ---: |
| MP4 constant | 625/24 | 25 | 25 | 24 | 0 |
| MP4 irregular | 625/24 | 25 | 25 | 24 | 11 |
| MKV constant | 25/1 | not supplied | 25 | 25 | 0 |
| MKV irregular | 0/0 (unavailable) | not supplied | 25 | 25 | 12 |

Both MP4 files report 0.960 seconds. Their nominal `r_frame_rate`
values differ (25/1 and 50/1); average rate and count alone cannot prove
cadence. For the MKV pair, all 25 decoded image hashes match exactly,
and both have 25 fps calculated from the first-to-last PTS interval.
The timeline receipt nevertheless rejects 12 frames shifted by -20 ms.

A separate container-specific observation: both MP4 files have 25
packets, yet the last packet at PTS 960 is flagged discard by the
default demuxer and only 24 frames decode. Reading with ffprobe's
`-ignore_editlist 1` as a **diagnostic control** reveals 25 decoded
frames. This demonstrates that a stored sample count can differ from
the default presented sequence. It does not show corruption or a
universal FFmpeg/MP4 defect. Edit lists may be intentional; do not
disable or strip them as a repair without checking author intent.
The existing receipt compares rendered sequence, not stored packets,
and correctly rejects the constant MP4 against the constant MKV.

Different encoders, muxers and FFmpeg versions may produce different
metadata. No media files, audio, commercial footage or playback
quality claims are distributed here.
