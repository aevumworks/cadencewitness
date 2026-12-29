# Same reported video aspect, different coding layer

A container-only aspect override can create inconsistent declarations.
This is separate from validating the reported MP4 stream geometry: two
deliveries can report the same 16:9 display ratio but only one agrees
with the extracted coding stream's SAR.

On FFmpeg/ffprobe 7.1.6, a fictional silent 320×240, four-frame H.264
video was encoded and copied to two new MP4 files. The container-only
copy used `-aspect 16:9`; the coherent control also used the
`h264_metadata=sample_aspect_ratio=4/3` bitstream-filter option. These
are controlled metadata experiments, not prescribed production encodings.

| Fixture | MP4 pasp | Extracted H.264 SAR | Layer receipt |
| --- | --- | --- | --- |
| Original square-pixel | 1:1 | 1:1 | match |
| Container-only copy | 4:3 | 1:1 | mismatch |
| Coherent control | 4:3 | 4:3 | match |

The two wide variants both report 16:9 in the MP4 stream and have the
same decoded native YUV sample hash as the original. The container-only
copy preserves the encoded packet hash too. A check of reported stream
geometry against the coherent wide variant cannot distinguish their
internal aspect disagreement.

```sh
python -B h264_aspect_layer_receipt.py delivery.mp4
```

For a small, trusted, ordinary single-video `avc1` MP4, the read-only
reviewer parses the explicit `pasp` sample-entry box directly. It copies
the selected H.264 stream into a temporary Annex-B fixture using FFmpeg
and compares the positive SAR and dimensions independently reported by
ffprobe on that elementary stream. Missing or ambiguous declarations
are unavailable evidence rather than an assumed square-pixel match.
It does not change the input, encode, scale, fetch a URL, render or play
the video. Exit 0 = layers agree; 1 = disagree; 2 = unsupported or
unavailable evidence. This is not an all-parameter-set or per-frame SPS
audit, a track-header display-size check, orientation/crop check,
visual-quality score or proof of intended aspect. Use the existing
timeline/geometry receipt separately to compare against an approved
reference.

```sh
python -B -m unittest test_h264_aspect_layer_receipt -v
```
