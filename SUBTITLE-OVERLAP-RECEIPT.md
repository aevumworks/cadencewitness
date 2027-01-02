# Preserve simultaneous plain subtitle lines when converting to MP4

Actual local FFmpeg 7.1.6 encoded a small silent black video and converted
16 fictional SRT cue families to MP4 mov_text and back to SRT. Native
conversion can truncate earlier overlapping cue intervals, despite a
successful command. In the observed cases 11/16 direct outputs were not
approved (nine with a changed timeline, two with invalid cue shapes);
the nine comparable failures lost 11,641 line-milliseconds. Explicit
ordered line stacking over every half-open interval, then the same FFmpeg
conversion, preserved all 16/16 approved timelines.

[Recorded observations](subtitle-overlap-observed.json). This is a narrow
plain-text delivery policy, not a claim about actual player rendering or
an assertion that all overlaps should be flattened. Use only when the
approved intent is that simultaneously active distinct lines are stacked
in original cue order in one track. Input is positive, start-ordered UTF-8
SRT with consecutive integer cue indices, at most 1000 cues, distinct
single plain-text lines, and 1 MiB. Style, markup, repeated text, multiline
source cues, speaker positioning and arbitrary ASS/WebVTT are not supported.
Line occupancy is compared, not speech, translations, font size, audio
alignment, or container playback.

```sh
python -I -S subtitle_overlap_receipt.py approved.srt projected.srt --source-sha256 APPROVED_DIGEST --project
python -I -S subtitle_overlap_receipt.py approved.srt muxed-back.srt --source-sha256 APPROVED_DIGEST
```

The first command explicitly authorizes the line-stack policy and stages a
new SRT file, checks it and publishes it exclusively on a controlled
same-filesystem hard-link-capable directory. It will never overwrite a
destination. The second command only reviews the decoded delivered SRT.
The source pin must be independently approved. Exit 0 matches, 1 differs,
2 invalid/unavailable evidence. Only silent synthetic video and original
placeholder text were used, no protected music or external media.

To replay the native matrix using an installed trusted FFmpeg, run
`python -S -B subtitle_overlap_native.py`. Raw native classifications may
vary by version; the proposed control must pass each case.

[Download the 4.4 KiB standalone kit](subtitle-overlap-kit.zip) with the actual
wrong and corrected decoded SRT files. Extract and follow README.md. Only
Python is required to reproduce the five verdicts; this does not recreate
the native mux. Both native FFmpeg 7.1.6 (system) and the pinned 7.0.2 static
binary packaged by imageio-ffmpeg 0.6.0 now yield the same 32-case receipt.
The hosted native replay uses that explicit binary to avoid unbounded system
package installation; `FFMPEG` may designate an already trusted binary.
