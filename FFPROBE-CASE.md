# Stored frame timestamps versus printed timestamps

A media file can contain exact rational presentation timestamps (PTS).
Reading the decimal display of a timestamp as an exact number can create
false differences between otherwise equal gaps. A remux to a coarser
container time base can instead genuinely quantize the stored PTS.

With FFmpeg/ffprobe 7.1.6, we generated 300 silent black frames at
30000/1001 fps and remuxed the video without re-encoding.

```sh
ffmpeg -f lavfi -i color=c=black:s=64x64:r=30000/1001 -frames:v 300 -an -c:v libx264 -pix_fmt yuv420p -video_track_timescale 30000 exact.mp4
ffmpeg -i exact.mp4 -map 0:v:0 -c copy -an remux.mkv
python3 ffprobe_timestamps.py exact.mp4 > exact-ms.txt
python3 ffprobe_timestamps.py remux.mkv > remux-ms.txt
python3 trace.py --error-ms 0 --min-gap-ms 1001/30 --input exact-ms.txt
python3 trace.py --error-ms .5 --min-gap-ms 1001/30 --input remux-ms.txt
```

Use new output filenames. The synthetic test uses libx264 for direct
comparability with the measurements below; the automated integration test
uses FFmpeg's built-in MPEG-4 encoder and small generated videos.

To inspect the two ffprobe representations directly:

```sh
ffprobe -v error -select_streams v:0 -show_frames -show_entries stream=time_base:frame=pts,pts_time,best_effort_timestamp,best_effort_timestamp_time -of json exact.mp4
```

Observed 299 consecutive gaps per file, compared with the intended
1001/30000-second interval using exact fractions:

| Data representation | Time base | Short gaps | Long gaps | Equal |
| --- | --- | ---: | ---: | ---: |
| MP4 integer PTS × time base | 1/30000 s | 0 | 0 | 299 |
| MP4 six-decimal PTS display treated as exact | — | 100 | 199 | 0 |
| MKV integer PTS × time base | 1/1000 s | 189 | 110 | 0 |

The MP4's printed timestamps deviate from exact timestamps by at most
1/3000000 seconds. The MKV timestamps have at most 1/2000 seconds of
phase deviation from the independently known MP4 source grid, which
justifies the 0.5 ms bound **for this fixture only**. The exact MP4
stored PTS are compliant at error zero; the remux timing relative to
the original grid is ambiguous at that bound. Neither result measures
display scheduling, dropped display frames, or decoder latency.

The extraction command reads an existing local video using ffprobe,
takes the explicitly selected stream's integer PTS and rational time
base, and emits absolute rational milliseconds in reported frame order.
It does not substitute best-effort/inferred timestamps, repair timestamps,
or silently sort them. Missing PTS, missing/nonpositive time base, empty
stream and decreasing frame order are rejected. Repeated and negative
PTS are preserved. It reads the complete ffprobe JSON in memory.
Only inspect media files you trust. No clock quantization bound is
automatically inferred from container metadata.

Tests: `python3 -m unittest test_ffprobe_timestamps -v`. The real-media
test is skipped if FFmpeg or ffprobe are not installed. It verifies
exact MP4 intervals, remux precision, and a deliberately omitted source
frame producing one two-step PTS gap, not a dropped-display-frame claim.

## Decode order is not presentation order

The official [ffprobe options](https://ffmpeg.org/ffprobe-all.html#Main-options)
distinguish packets from decoded frames. With B-frames, packet PTS can
legitimately decrease in demuxing order. They are not a display-cadence
trace. We generated two silent 90-frame H.264 clips on FFmpeg 7.1.6:

```sh
ffmpeg -f lavfi -i 'testsrc2=size=160x90:rate=30:duration=3' -an -c:v libx264 -pix_fmt yuv420p -bf 0 -g 30 -x264-params 'b-adapt=0:scenecut=0' -video_track_timescale 30000 b0.mp4
ffmpeg -f lavfi -i 'testsrc2=size=160x90:rate=30:duration=3' -an -c:v libx264 -pix_fmt yuv420p -bf 3 -g 30 -x264-params 'b-adapt=0:scenecut=0' -video_track_timescale 30000 b3.mp4
ffprobe -v error -select_streams v:0 -show_packets -show_entries stream=time_base:packet=pts,dts -of json b3.mp4
python3 ffprobe_timestamps.py b3.mp4
```

All counts below refer to adjacent differences of 90 records (89 gaps),
using the exact intended 1000-tick interval in a 1/30000-second time base.

| Video | B-frames | Decreasing packet PTS | Other nonuniform packet PTS gaps | Equal decoded frame PTS gaps |
| --- | ---: | ---: | ---: | ---: |
| b0.mp4 | 0 | 0 | 0 | 89 |
| b3.mp4 | 63 | 42 | 45 | 89 |

The B-frame clip begins with packet PTS `0,4000,2000,1000,3000` while
frame PTS are `0,1000,2000,3000,4000`. DTS increments regularly in both
clips; it measures decode timing, not presentation. Sorted packet PTS
also happen to match decoded-frame PTS in these particular clips, but
sorting packets is not a general substitute for inspecting decoded frames.
The existing frame extractor and decoded hash adapter both passed on both
clips (90 frames, zero adjacent equal hashes). This is a controlled media
fixture, not a claim about actual display, subjective motion, dropped
frames, or all containers. The accompanying automated test uses the
built-in MPEG-4 encoder with B-frames and verifies the distinction.

### Exact timestamp conversion cost

The parser checks ordering on integer PTS (the stream scale is strictly
positive), computes the milliseconds-per-tick rational once, and converts
each PTS once. Negative and repeated PTS remain legal; a decreasing PTS
still fails at its original frame. The resulting list contains exact
`Fraction` values, not floating-point timestamps.

A local Python 3.12 comparison to commit `8bea38a` used 300,000 synthetic
frame rows, stream index 0, time base `1/30000`, and PTS
`(i // 2 - 100) * 1001`. All 300,000 values matched. Four alternating
runs of each parser gave medians 1.189 s before and 0.657 s after (about
45% less conversion time). This measures conversion of an already parsed
dictionary, not FFmpeg decoding or total CLI throughput. Runtime varies.
The independent integer-rational oracle and native video tests run with
`python -B -m unittest test_ffprobe_timestamps -v`.

### Long framehash witness without a second in-memory frame table

The optional repeated-frame inspector writes native SHA-256 framehash
output to an automatically cleaned seekable scratch file, then
independently compares each exact record with the source PTS while
retaining only the current equal-content run and completed report runs.
The actual source PTS list is still required. Header validation, hash
and byte-count identity, exact rational grid and late malformed/count
rejection are unchanged. There is no display-freeze inference.

Compared with `4db6b89`, a synthetic 150,000-frame, 14,178,019-byte
framehash capture (time base 1/30000, increment 1001, alternating
SHA-256-shaped fixture values, identical frame sizes) gives the same
complete report: zero equal adjacent pairs. With source times and
input capture already allocated, local Python 3.12 extra traced peak
during comparison was 60,067,334 bytes before and 17,789 after.
Three-run median comparison time was 1.782 s vs 0.527 s. This is
not total process memory or FFmpeg throughput; the scratch file
requires disk space, and report size grows with actual repeat runs.

Actual local FFmpeg 7.1.6 lossless FFV1 test video (64×64, 60 fps,
60 seconds, one additional second of cloned frames, no audio) produced
3,660 verified frames, 60 equal adjacent pairs and one repeat run
in both implementations. Independent malformed, short, extra and
wrong-grid controls retain rejection.

```sh
python -B -m unittest test_frame_repeats test_ffprobe_timestamps
```
