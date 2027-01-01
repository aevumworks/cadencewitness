# Seek frame identity is separate from continuous decode

[LosslessCut's closed multi-edit-list experiment #3057](https://github.com/mifi/lossless-cut/issues/3057)
reported that its particular files played correctly but seeked incorrectly
near seams. We did not reproduce that multi-edit-list case: no existing
fixture was available. Do not treat those findings as universal.

This bounded control creates silent 10 fps synthetic H.264 clips with
binary frame labels, one ordinary re-encoded control and one single
stream-copy edit. FFmpeg 7.1.6 decoded the expected 20 labels in order in
both. Twelve shuffled exact frame-timestamp requests (including repeats)
were run with input-side and output-side seeking in each file: all 48
returned the intended label in this environment. This is an actual
FFmpeg frame identity check, not player/GUI scrubbing, temporal-interior
semantics, multi-edit seeking, or visual quality equivalence.

```sh
python -S seek_frame_receipt.py examples/seek-frame/plan.json examples/seek-frame/input.json --plan-sha256 2485e544a1a942404c860db7094bbd17982e80777a35afd78d4d94be82948777
```

The independent request roster pins the expected label for each exact
timestamp. A different label is a mismatch; missing/null observations
remain unavailable, never an inferred pass; repeated seeks use distinct
request IDs. It does not decode arbitrary videos on its own. Native
observations are in `seek-frame-observed.json`; three regression tests
also distinguish stale, missing, and unexpected evidence. Reproduce the
invented control with `python seek_frame_native.py` and a local FFmpeg
with libx264 support. No audio, protected media, or user files are used.
