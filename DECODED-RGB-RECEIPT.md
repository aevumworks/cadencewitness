# Verify converted RGB against a separately approved reference

A native video packet or YUV sample hash does not establish that a declared
color interpretation produces the expected RGB. The existing
[color declaration receipt](COLOR-METADATA-RECEIPT.md) checks metadata; this
additional narrow check compares actual converted RGB24 bytes against an
independently authored RGB reference with an explicitly approved per-channel
absolute tolerance.

Actual local FFmpeg/ffprobe 7.1.6 created a one-frame 32×16 FFV1/yuv444p
Matroska clip from eight fictional RGB tiles, with BT.601 or BT.709 matrix
and limited or full range. For each of four starting interpretations, four
stream-copy relabels were created. All 16 kept decoded native YUV bytes
identical to their respective starting video; stream declarations were
checked independently. The unchanged matrix and range controls all
matched the authored RGB within 1–2 channel levels. The twelve mismatched
declaration copies exceeded the approved tolerance of 3 (maximum error
17–52 channel levels). This is an intentionally changed metadata case,
not an FFmpeg bug claim, actual calibrated display measurement, or proof
of universal player behavior. See [recorded native cases](decoded-rgb-observed.json).

Given a trusted, independently approved single RGB24 image and an actual
converted single-frame raw RGB24 file of the same exact dimensions:

```sh
python -I -S decoded_rgb_receipt.py approved.rgb observed.rgb --width 32 --height 16 --tolerance 3 --source-sha256 APPROVED_DIGEST
```

The receipt requires the exact byte roster, reports maximum absolute
channel error and violating channel/pixel counts, and never modifies files.
Exit 0 accepted, 1 mismatch, 2 invalid or unavailable evidence. 64 MiB
maximum, width/height 1–8192; no gamma, ICC, HDR, chroma siting, visual
perceptual metric, actual display color grading, rotation, timestamps,
or arbitrary multi-frame support. For actual video, select the correct
frame explicitly and derive observed RGB through your approved conversion
path. The tolerance belongs to the source contract, not a generally
recommended color tolerance. No external recording or audio.

The full native replay can be run locally with trusted FFmpeg/ffprobe:
`python -S -B decoded_rgb_native.py`. Hosted native tests require all sixteen
YUV-copy controls and four exact-declaration RGB controls; detailed wrong
declaration error values are recorded observations, not asserted across
every FFmpeg release.
