# Filename PTS is not source time: verify extracted frame delivery

FFmpeg's [image2 muxer](https://ffmpeg.org/ffmpeg-formats.html#image2-1)
can name files using output packet PTS. The integer is expressed in
the output time base, not necessarily the original video's PTS or
milliseconds. If several packets are assigned the same filename,
checking that every *unique filename* exists misses those collisions.

## Actual silent synthetic replay

FFmpeg 7.1.6; use three new, empty directories in a scratch folder.
These commands generate a six-frame silent video from FFmpeg's own
test pattern; no external video or audio is fetched.

```sh
ffmpeg -f lavfi -i 'testsrc2=size=160x90:rate=30:duration=0.2' -an -c:v mpeg4 -q:v 2 -bf 0 -video_track_timescale 90000 source.mp4
mkdir exact coarse
ffmpeg -i source.mp4 -an -fps_mode passthrough -enc_time_base 1:90000 -threads 1 -stats_mux_pre exact.stats -stats_mux_pre_fmt '{pts} {tb}' -frame_pts 1 exact/frame_%d.png
ffmpeg -i source.mp4 -an -fps_mode passthrough -enc_time_base 1:10 -threads 1 -stats_mux_pre coarse.stats -stats_mux_pre_fmt '{pts} {tb}' -frame_pts 1 coarse/frame_%d.png
python image_pts_receipt.py exact.stats exact
python image_pts_receipt.py coarse.stats coarse
```

The final FFmpeg command is an intentional negative control, not a
recommended production setting. The [mux statistics option](https://ffmpeg.org/ffmpeg.html)
records each packet immediately before muxing. Actual results:

| Output time base | Packet PTS values | Files | FFmpeg exit | Receipt exit |
| --- | --- | ---: | ---: | ---: |
| 1/90000 | 0, 3000, 6000, 9000, 12000, 15000 | 6 | 0 | 0 |
| 1/10 | 0, 0, 1, 1, 1, 2 | 3 | 0 (warnings) | 1 |

The coarse trace had two packets for PTS 0 and three for PTS 1. In a
separate replay, SHA-256 of the PNG bytes identified the three surviving
images as source sequence indices 1, 4 and 5 (zero-based). All three
expected unique coarse filenames existed. The warnings and observed
overwrites are consequences of this deliberately coarse setup, not
a claim that FFmpeg's default extraction is defective.

## Use the receipt

For an independently captured, complete single-stream trace generated
with the exact format above and an extraction whose filename pattern
is literally `frame_%d.png`, the read-only helper checks repeated
integer PTS names, missing, extra matching names, and nonregular or
empty files. It refuses mixed time bases, malformed traces, more than
100,000 packets/entries or a trace over 2 MiB. Other filename patterns
are not inspected.

Exit 0 means every expected unique packet-name mapping has one packet
and an existing nonempty regular file. Exit 1 means a discrepancy.
Exit 2 means the check could not be made. It does not prove that the
trace is complete, identify whether a packet was written successfully,
compare PNG pixels to the input, establish the source-frame time,
or validate motion, display behavior or video quality. Use a fresh
output directory and independently retain the run's trace. It never
repairs or overwrites files.

The actual FFmpeg test is skipped if the mux statistics option is
unavailable. The pure receipt checks run without FFmpeg.

```sh
python -m unittest test_image_pts_receipt -v
```
