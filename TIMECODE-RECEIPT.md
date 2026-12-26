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
