# Video color declarations are a separate delivery contract

Matching frame timestamps and native YUV samples does not establish
that the same RGB values will be produced by a color conversion.
In an offline synthetic FFmpeg 7.1.6 experiment, a silent four-frame
64 × 64 FFV1 Matroska video was copied to a new container with only
its declared color range changed from limited (`tv`) to full (`pc`).
A second stream-copy control retained the original declaration.

| Observation | Reference vs range-changed copy |
| --- | --- |
| Encoded packet data SHA-256 | Identical |
| Decoded YUV420p bytes | Identical |
| Decoded frame PTS | Identical: 0, 250, 500, 750 |
| ffprobe `color_space` | bt709 in both |
| ffprobe `color_range` | tv versus pc |
| FFmpeg RGB24 conversion | 16,384 of 16,384 pixel positions differ |

The unchanged-range copy matches in the same checks. This is a
deliberately altered metadata fixture, not an encoding recommendation,
an FFmpeg fault, or a claim about every video player. The RGB result
is from this exact FFmpeg conversion, not a measured display.

For a delivery that must retain specified color declarations, compare
the corresponding fields reported for the first video stream:

```sh
python color_metadata_receipt.py approved.mkv delivered.mkv --field color_range --field color_space
```

Other selectable fields are `color_primaries` and `color_transfer`.
Missing or unspecified declarations are unknown, not equal, even when
both files lack the field. Exit 0 means all selected declarations match;
1 means a difference; 2 means an unavailable/unknown check without a
known difference. It never changes either file. It does not inspect
per-frame changes, HDR side data, ICC profiles, color transforms,
content quality or all streams; use it alongside the timestamp
and decoded-frame checks, not as a color grading validator.

```sh
python -m unittest test_color_metadata_receipt -v
```

The optional native replay generates the test clips locally and uses
FFmpeg/ffprobe; no external recordings or audio are used.
