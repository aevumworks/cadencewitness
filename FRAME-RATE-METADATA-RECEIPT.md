# Review a rate declaration against the decoded video track

[PhotoPrism #6008](https://github.com/photoprism/photoprism/issues/6008)
describes a GoPro fractional frame-rate metadata tag being interpreted
as a large scalar. This independent tool compares an explicitly
supplied declaration with a measured video stream; it does not
assume that the declaration is the same as the actual frame count.

FFmpeg/ffprobe 7.1.6 created and decoded twelve tiny invented MP4
clips at 50, 30000/1001 and 24 fps. Each track had one synthetic
container text tag, correct, wrongly concatenated, zero denominator
or malformed. All twelve tags were read back verbatim, and all
3 matching, 3 mismatching and 6 invalid declarations were classified
correctly. All 1,848 decoded frames were counted explicitly across
the twelve files. No original camera video, ExifTool, PhotoPrism,
GoPro maker tag or database was tested: the synthetic free-form tag
is explicitly named FixtureVideoRate. Source clip bytes were unchanged
by readback.

```sh
ffprobe -v error -count_frames -show_streams -of json my-video.mp4 > probe.json
python -S -B frame_rate_metadata_receipt.py probe.json --stream-index 0 --declared-rate "50000 1000"
```

The receipt accepts decimal, slash rational, or space-delimited
numerator/denominator representations without collapsing digits.
It checks exact declared rate against the chosen stream's reported
average rate and records the independently decoded frame count, not
a frame count estimated by multiplying metadata rate with duration.
An explicitly rounded 29.97 differs from exact 30000/1001 by design;
variable-rate capture may legitimately differ from its nominal rate.
A mismatch is a review finding, not proof of video corruption.
No metadata, video, or account is changed. No frame-timing or
capture-device provenance is inferred.

[Actual twelve-file controls](frame-rate-metadata-observed.json).
Replay with local FFmpeg/ffprobe and libx264 using
`python frame_rate_metadata_native.py`.
