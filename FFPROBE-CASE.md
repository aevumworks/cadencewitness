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
