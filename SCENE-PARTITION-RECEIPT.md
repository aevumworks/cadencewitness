# Scene transitions are not the full segment roster
In a slide recording, a detector returns changes, not necessarily the
first and last presentation boundaries. A caller that pairs only
consecutive change points can discard the first and last slide; a static
recording may produce no segments at all. [LosslessCut #3436](https://github.com/mifi/lossless-cut/issues/3436)
describes these symptoms. This experiment does not run or diagnose
LosslessCut: it demonstrates the separate segment-construction contract.

Twelve actual silent synthetic FFV1 videos (six alternating black/white
hold schedules at 10 and 24 fps) were written and decoded with FFmpeg
7.1.6. FFprobe verified frame counts; FFmpeg's scene threshold selected
every independently programmed change on these fixtures. The intentionally
naive pairing of only interior cuts omitted 110 frames in aggregate;
adding source start and end boundaries passed all 12 controls. The
one-slide control has no detected internal change yet needs one segment.

```sh
python -B scene_partition_native.py
python -S -B -m unittest test_scene_partition_receipt
```

The no-install Python receipt works on approved decoded frame-index
boundaries, not rounded timestamps. Example plan:
`{"total_frames":20,"cuts":[5,15]}`.
The complete half-open intervals are `[[0,5],[5,15],[15,20]]`.
For your own plan, pin its SHA-256 and run:

```sh
python -S -B scene_partition_receipt.py plan.json --plan-sha256 <digest>
python -S -B scene_partition_receipt.py plan.json actual-segments.json --plan-sha256 <digest>
```

The first command emits the complete partition and the second checks an
actual delivered segment list. Reports source-frame coverage, missing
leading/trailing ranges and overlapping frame occurrences; also checks
exact boundary order. No frame enumeration is needed by the receipt.
This does not claim to detect all scene changes, guarantee precise media
cuts, map arbitrary VFR timestamps, or verify encoded segment contents.
