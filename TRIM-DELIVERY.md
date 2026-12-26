# Twenty stored samples, only nineteen decoded frames

A delivered MP4 can describe twenty video samples and still produce
nineteen decoded frames under the default demuxer behavior. This is a
small, reproducible acceptance case for video creators, complementing
[BatchReceipt's segment delivery replay](https://github.com/aevumworks/batchreceipt/blob/482f3587793eece4fa39f04f592bc1aa0a63ba74/examples/FFMPEG-SEGMENT-DELIVERY.md).
Counting files, counting container samples, and checking decoded clip
identity answer different questions.

## Replay on a generated clip

Requires Python, FFmpeg/FFprobe, and libx264. From a fresh temporary
directory (not the directory containing your own edits), set
`CADENCE` to the absolute path to a CadenceWitness checkout.

```sh
mkdir reference trimmed fixed
ffmpeg -v error -f lavfi -i testsrc2=size=160x90:rate=10:duration=6 \
  -c:v libx264 -crf 0 -g 20 -keyint_min 20 -sc_threshold 0 \
  -pix_fmt yuv420p source.mp4
ffmpeg -v error -i source.mp4 -c copy -f segment -segment_time 2 \
  -reset_timestamps 1 'reference/%d.mp4'

for n in 0 1 2; do
  filter="trim=start_frame=$((20*n)):end_frame=$((20*(n+1))),setpts=PTS-STARTPTS"
  ffmpeg -v error -i source.mp4 -vf "$filter" \
    -c:v libx264 -crf 0 -pix_fmt yuv420p "trimmed/$n.mp4"
  ffmpeg -v error -i source.mp4 -vf "$filter" -r 10 \
    -c:v libx264 -crf 0 -pix_fmt yuv420p "fixed/$n.mp4"
done
```

Inspect reported sample count, decoded count and selected video duration:

```sh
ffprobe -v error -count_frames -select_streams v:0 \
  -show_entries stream=nb_frames,nb_read_frames,duration -of json trimmed/0.mp4
ffprobe -v error -ignore_editlist 1 -count_frames -select_streams v:0 \
  -show_entries stream=nb_frames,nb_read_frames,duration -of json trimmed/0.mp4
ffprobe -v error -select_streams v:0 -show_entries packet=pts,duration,flags \
  -of csv=p=0 trimmed/0.mp4
```

Then compare the delivered clip against an independently verified
reference. The first command intentionally exits 1; run these separately.

```sh
python "$CADENCE/timeline_receipt.py" --require-stream-duration reference/0.mp4 trimmed/0.mp4
python "$CADENCE/timeline_receipt.py" --require-stream-duration reference/0.mp4 fixed/0.mp4
```

## Observed on FFmpeg/FFprobe 7.1.6, Linux

All producer commands returned zero. For each of the three slots:

| MP4 output | Reported samples | Default decoded frames | Reported video duration | Timeline receipt |
| --- | ---: | ---: | ---: | ---: |
| Aligned stream copy | 20 | 20 | 2.0 s | Reference |
| Default trim re-encode | 20 | 19 | 1.9 s | 1 |
| Trim with explicit 10 fps | 20 | 20 | 2.0 s | 0 |

For the first default-trim output, the final packet has PTS 19456 at
time base 1/10240 and a discard flag, with duration unavailable.
Probing while ignoring edit lists displayed all twenty decoded frames
but still reported a 1.9-second stream: this is a diagnostic, not a
repair. A separate output produced with `-use_editlist 0` also had twenty
decoded frames and exact frame PTS, yet a 1.9-second reported stream
duration, so the duration-aware receipt still rejected it. Do not assume
equivalent frame counts mean equivalent clip end times.

An independent raw YUV420P decode of the complete source produced
60 frames. For each reference and explicit-rate output, all 20 frames
were byte-identical to the corresponding contiguous source slice.
The two aligned sets had matching rational PTS and duration too.
This gives an independent positive control rather than assuming the
reference muxer alone is correct.

As a second negative control, exchange the filenames of reference slots
0 and 1 in a separate copy. All files remain present, with 20 frames,
matching exact PTS and 2.0 seconds of reported video stream duration.
The timeline receipt rejects both wrong clips on decoded content
and accepts the unchanged third clip.

## Scope

The explicit frame-rate command is a measured positive control for this
specific, known constant-frame-rate source. It is not a universal
fix for variable-rate clips or real projects; changing rate may itself
duplicate/drop frames. A producer log, header field and default decoder
do not necessarily report the same thing. Nor do these offline checks
establish playback behavior in every editor, invisible packet custody,
audio equivalence, or subjective visual quality. Use independently
approved reference frames and timing; the tool does not infer your
intended edit.
