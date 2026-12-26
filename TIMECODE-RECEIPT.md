# Source timecode can change when the video does not

Editing and review workflows may depend on source timecode independently
of the video's relative packet timestamps. An offline experiment using
FFmpeg 7.1.6 generated a short 64×64 MPEG-4 MOV at 30000/1001 frames/s with
explicit timecode. Four stream-copy deliveries preserved the video packet
hash, decoded frame hash, and exact ffprobe packet PTS/DTS/duration values:

| Delivery | Reported video and tmcd labels | Review |
| --- | --- | --- |
| Control | 01:00:00;00 | same |
| Shifted | 01:00:01;00 | different |
| Changed separator | 01:00:00:00 | different |
| No tmcd track or video label | absent | different |

The native replay creates fictional frames; it does not use customer media.
Use the opt-in check when exact reported timecode evidence is required:

```sh
python timecode_receipt.py approved.mov delivered.mov
python -m unittest test_timecode_receipt -v
```

The supported scope is a single reported video stream with a unique
reported `tmcd` track in the approved reference. The tool compares literal
reported video and tmcd labels, average frame-rate strings and track count.
Exit 0 means these observations match; 1 means an observed difference
(including loss of the originally reported evidence); 2 means unavailable
or ambiguous reference/track inventory or a probe failure. It does not
interpret drop-frame arithmetic, establish a track association, decode
timecode samples, prove per-frame timecode continuity, or validate all
container metadata. It is not a replacement for the timeline, packet or
decoded-frame checks. Use independent source approval, not a timecode
inferred from whichever delivery arrived.

## Native editorial label-boundary replay

One reason to preserve the exact source timecode declaration is that the
same frame ordinal can carry a different label. With FFmpeg 7.1.6's
`drawtext` filter at 30000/1001, starting from zero, we rendered the
timecode dynamically and sampled these four zero-based ordinals. Eight
dynamic decoded frame buffers matched independently rendered literal
labels byte-for-byte (DejaVu Sans Mono font):

| Frame ordinal | Drop-frame label | Non-drop label |
|---:|---|---|
| 1799 | 00:00:59;29 | 00:00:59:29 |
| 1800 | 00:01:00;02 | 00:01:00:00 |
| 17982 | 00:10:00;00 | 00:09:59:12 |
| 18000 | 00:10:00;18 | 00:10:00:00 |

The minute boundary skips **labels**, not frames. The ten-minute numeric
label corresponds to ordinals 17982 and 18000 respectively, an 18-frame
difference in this controlled zero-start case.

```sh
python timecode_label_replay.py --font /path/to/monospace.ttf
```

The optional replay requires FFmpeg with drawtext support and a local
TrueType font containing the label glyphs. It renders fictional solid
frames, samples the four positions, and compares them to literal label
controls rendered with the same font. Two independent runs produced
identical aggregate JSON. No NLE or actual conform process was tested;
this is a native FFmpeg label experiment, separate from the stored MOV
metadata check above.
