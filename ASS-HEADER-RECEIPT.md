# Identical subtitle packets can render in different places

ASS (Advanced SubStation Alpha) subtitle tracks in Matroska carry
style/initialization information separately from individual dialogue
packets. See [Matroska's ASS codec mapping](https://www.matroska.org/technical/codec_specs.html#s_textass).
Comparing subtitles after conversion to plain text, or comparing only
packet bytes and timing, is therefore insufficient for an exact styled
delivery contract.

For two trusted local files with a selected ASS track:

```sh
python ass_receipt.py approved.mkv candidate.mkv
python ass_receipt.py approved.mkv candidate.mkv --reference-subtitle-stream 1 --subtitle-stream 0
```

Exit 0 requires equal SHA-256 of FFprobe's reported codec initialization
bytes, ordered packet sizes and hashes, and exact rational PTS/durations.
Exit 1 means at least one differs; exit 2 means the comparison could not
be made. Missing header hashes and non-ASS tracks are refused.
Only comparison results, not subtitle contents or hashes, are emitted.

## Actual local rendering control

FFmpeg/ffprobe 7.1.6 and the libass subtitles filter. A fictional
20-frame black video with one invented dialogue cue, 200–1200 ms.
The same ASS dialogue packet uses the Default style in both tracks.
Only the header's style alignment changes from bottom center (2)
to top center (8).

| Evidence | Unchanged | Header alignment changed |
| --- | --- | --- |
| Packet count | 1 | 1 |
| Exact dialogue bytes, PTS, duration | match | match |
| Codec initialization SHA-256 | match | differs |
| 20 rendered frame hashes | match | 10 differ (cue frames 2–11) |
| ASS receipt | 0 | 1 |

The independent FFmpeg render uses the actual muxed subtitles in
each Matroska file. Both conversions preserve the original subtitle
packet; the differing rendered pixels corroborate the header-only
change. The regression also exercises the actual receipt CLI for
unchanged input, a style difference and missing input. No input is
edited by the comparison.

```sh
python -m unittest test_ass_receipt test_subtitle_receipt -v
```

This is **not** a general ASS renderer or equivalence classifier.
Different but visually equivalent initialization bytes can trigger
review. Matching header and packets does not establish identical
font attachments, renderer versions, font substitution, display
transforms, accessibility, subtitle language, or subjective appearance.
The render test requires FFmpeg with libass and an available font;
the exact-byte receipt itself does not render. Files are bounded to
128 MiB and trusted local files only, and the selected tracks must
have positive packet durations. Keep the original approved media local.
