# Same frames and timing, wrong sequence

If a frame exporter names files `frame_1` through `frame_12`, a caller
that sorts names lexicographically instead of by the independently known
frame index changes the sequence. Counting images, comparing a set of
hashes, or checking exact presentation timestamps cannot establish frame
identity at each position.

This closed silent fixture generates twelve distinct 64×64 RGB frames.
Python supplies the intended numeric order and an ordinary lexicographic
sort separately as rawvideo input. Both are encoded by actual FFmpeg at
30 fps, FFV1 lossless in MKV, with the same decoded pixel format. It is a
caller-order example, not a claim that FFmpeg's numbered image-sequence
reader sorts filenames incorrectly.

```sh
python filename_order_replay.py
python -m unittest test_filename_order_replay -v
```

Observed on FFmpeg 7.1.6:

| Check | Result |
| --- | --- |
| Reference and candidate frame count | 12 / 12 |
| Exact rational frame PTS | Equal |
| Multiset of decoded frame size/hash pairs | Equal |
| Distinct reference frames | 12 |
| Different decoded frame positions | 11 |
| Existing timeline receipt | Reject |
| Reference compared to itself | Pass |

The existing `timeline_receipt.py` compares ordered decoded identities
and PTS against an independently approved reference. It does not infer
alignment or reconstruct missing frames: in the mismatching case offset
runs are unavailable. A lossless synthetic control is not a universal
perceptual comparison; intentionally different edits should be reviewed
against their own approved sequence. No music, audio, external footage,
source videos or personal files are used or distributed.
