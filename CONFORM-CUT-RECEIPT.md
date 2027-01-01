# Exact editorial cut boundaries across frame rates

When converting a straight-cut track to an integer target frame grid,
rounding each clip duration independently may accumulate drift. Even
preserving the final duration does not ensure the interior edits match.
The historical [OpenTimelineIO issue #468](https://github.com/AcademySoftwareFoundation/OpenTimelineIO/issues/468)
describes this general concern. The following is an independent
conform-policy experiment, **not** a current OTIO defect claim.

For an approved rational source segment roster, this checker uses
exact fractions and explicitly chosen nearest-integer (ties upward)
rounding of every cumulative boundary relative to frame zero.
Adjacent target intervals share each boundary. This does not promise
that every source edit can be represented on a coarser frame grid:
positive source segments that collapse to zero frames are flagged
and cannot pass. Different editorial intents, timecode origins,
transitions, speed effects, overlapping tracks, available media ranges,
audio samples and frame contents require separate evidence.

```sh
python -S -B conform_cut_receipt.py approved.json target-ledger.json --require-approved-sha256 APPROVED_SHA256
```

Example approved plan:
`{"target_rate":[30,1],"segments":[{"id":"shot-a","frames":1,"rate":[24,1]},{"id":"shot-b","frames":1,"rate":[24,1]}]}`.
Candidate ledger: an ordered list of objects with exact `id`, integer
half-open `start`, and integer exclusive `end` in the target rate.
Pin the independent plan before exporting the candidate. Exit 0
match, 1 difference or unrepresentable segment, 2 unavailable.
The checker only reads the two named JSON files; no rendering,
media relinking or timeline edits. This is one specified policy,
not a universal optimal retiming method.

## Native OpenTimelineIO trial

OpenTimelineIO 0.18.1 generated, serialized and re-read 588 invented
segments (clips and gaps, no media files) with four straight-cut
layouts. Native fractional boundaries agree with the independently
computed rational values within the chosen 1e-8 target-frame
observation tolerance. The policies below are separate downstream
integer conversions, not behavior attributed to an editor:

| Layout | Exact rounded endpoint | Independently rounded lengths | Changed cut intervals |
| --- | ---: | ---: | ---: |
| 8 one-frame 24→30 cuts | 10 | 8 | 7 |
| 64 three-frame 24000/1001→30000/1001 cuts | 240 | 256 | 62 |
| 512 alternating 24/25→30 cuts | 1046 | 1025 | 500 |
| 4 one-frame 60→24 cuts | 2 | 0 | 3 |

Three representable prefix-boundary plans match. In each of those
three cases an additional deliberately shifted interior boundary
keeps the **same final frame count** but changes two approved
intervals, and fails. The coarse 60→24 grid gives two zero-length
segments even under the approved prefix policy and is refused.
[Captured evidence](conform-cut-observed.json) records eleven
real CLI comparisons. No DaVinci, FCP or Premiere import was performed.

```sh
python -S -B -m unittest test_conform_cut_receipt
python -m pip install opentimelineio==0.18.1
python -B conform_cut_native_replay.py
```
