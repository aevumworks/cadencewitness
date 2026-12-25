# Subtitle packet timing is a separate delivery contract

Two video files can have identical decoded frame sequences and exact
video timestamps, yet differ in their subtitle timing or text payload.
The existing video receipt intentionally does not inspect subtitles.

For a local video containing a SubRip subtitle track, run:

    python subtitle_receipt.py approved.mkv delivered.mkv --subtitle-stream 0

The selected subtitle ordinal is zero-based, independently of video
stream numbering. The narrow check uses ffprobe's packet payload
hashes and byte sizes, plus PTS and positive duration in exact
rational milliseconds. Equal payload sequence and equal timing are
both required. Exit 0 matches, 1 differs, 2 cannot complete.
The report contains zero-based packet positions and time offsets,
not subtitle text or raw hashes. It reports timing offsets only when
the full ordered payload sequence matches. It refuses missing,
empty, non-SubRip or invalid selected tracks rather than guessing.

## Actual silent-video replay

FFmpeg/ffprobe 7.1.6 generated a three-second, 30-frame silent FFV1
test-pattern video. A synthetic three-cue SRT file was muxed into
Matroska using stream copy; two controls changed just the second cue
start/end by 200 ms, or its text. No music or external media is used.

| Candidate | Existing video receipt | Subtitle payload sequence | Subtitle timing | New receipt |
| --- | --- | --- | --- | --- |
| Same asset | matches | matches | matches | exit 0 |
| Cue B delayed 200 ms | matches | matches | differs | exit 1 |
| Cue B text changed | matches | differs | matches | exit 1 |

All selected tracks have three subtitle packets, each with the same
500 ms duration. The shifted candidate's starts are 200, 1200,
2000 ms, rather than 200, 1000, 2000. The exact offset is reported
for packet index 1. The real integration test also checks a missing
subtitle track (exit 2).

    python -m unittest test_subtitle_receipt -v

This is a packet-level delivery receipt, not a subtitle rendering or
language-quality audit. It does not validate accessibility, text
equivalence across different subtitle encodings, style metadata,
player behavior, track language/default flags, hardcoded subtitles,
audio sync, or subtitle correctness against speech. It does not
modify media, map other tracks, or auto-retime. A deliberate subtitle
change should be accepted only against an appropriately approved
reference. Only inspect local media files you trust.

## Verify an independently approved SRT directly

You do not need to create a reference video with the same muxer.
The actual CLI also accepts a standalone SubRip source as the
reference when ffprobe reports a valid SubRip stream on that side:

    python subtitle_receipt.py approved.srt delivered.mkv

In the actual synthetic replay the approved SRT matches the correct
delivery and rejects both the shifted and changed-text delivery.
For a two-track delivery where the wanted track is second, select
both sides independently:

    python subtitle_receipt.py approved.srt bilingual.mkv --subtitle-stream 1 --reference-subtitle-stream 0

The existing candidate ordinal defaults to zero and is also the
reference ordinal unless explicitly overridden. The new real test
muxes a changed-text first subtitle track and the correct second
track; the first fails, the missing second reference track is
unavailable, and the explicit second-to-first comparison succeeds.
Track ordinals are caller-specified; no language detection, subtitle
transcoding equivalence, or automatic track selection is implied.
