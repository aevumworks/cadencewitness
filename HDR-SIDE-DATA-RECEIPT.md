# Detect late HDR mastering and content-light declaration changes

A clip can have identical decoded 10-bit frames, exact presentation
timestamps and BT.2020/PQ stream color declarations, yet carry different
reported mastering-display or content-light levels starting midway through
the video.

An actual native FFmpeg/libx265 experiment creates original silent
64 × 64 lossless HEVC segments. Concatenating two identical four-frame
segments makes the eight-frame reference. Replacing only the metadata
profile of the second segment preserves the decoded YUV420p10le bytes and
stream color fields. The reported per-frame metadata differs starting at
decoded frame 4 (1 second):

| Delivery | Eight-frame YUV and PTS | Mastering differences | Content-light differences |
| --- | --- | ---: | ---: |
| Reference | identical | 0 | 0 |
| Second segment: peak 1000 → 4000 nits | identical | 4 | 0 |
| Second segment: MaxCLL/MaxFALL 1000/400 → 4000/1000 | identical | 0 | 4 |

In an additional four-frame control, omission of the selected metadata
does not change the YUV bytes. The reference's known declarations missing
from the received file are a difference; comparing two files without
approved declarations is unavailable, not evidence of a match.

```sh
python -B hdr_side_data_receipt.py approved.mkv delivered.mkv --field mastering --field content_light
```

The receipt compares selected first-stream (or explicit `--video-stream`
ordinal) decoded frame side data at exact rational presentation times.
It requires the timeline to match, compares complete normalized rational
mastering values and positive reported MaxCLL/MaxFALL, and identifies the
first mismatching frame and timestamp. Zero light-level information is
unknown. Missing, duplicated, invalid and out-of-budget evidence fails
closed; a known difference exits 1, fully matched exits 0, unavailable
without known difference exits 2. Optional
`--require-approved-sha256 HEX` binds the approved artifact bytes.
The bounded checker uses ffprobe only and never edits a clip.

This is a receipt of **reported** frame metadata, not proof of HDR
rendering, actual display capability, tone mapping quality, actual
captured dynamic range, or bitstream-level provenance. It cannot tell
whether a decoder inherited a prior metadata declaration. Use it with
the existing frame/timestamp and color declaration receipts.

```sh
python -B -m unittest test_hdr_side_data_receipt -v
```

The native test creates only fictional silent media and requires
FFmpeg with libx265. No external recordings are used.
