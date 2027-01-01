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

## Interior-time seeking: choose the correct contract

At time 0.05 s in a zero-origin 10 fps clip, the presentation interval is
the frame starting at 0.0 s. A first-sample-at-or-after search instead
selects the 0.1 s frame. Near the exclusive end of a clip, the latter
may have no frame at all even while the final presentation interval exists.

Actual FFmpeg 7.1.6 on the same ordinary and single-edit silent controls:
8 interior requests per clip and mode, 32 requests total. All followed
the first-sample-at-or-after policy (28 returned the next frame; four
returned **no frame**). None satisfied the containing-interval policy.
Independent rational snapping to the start of the containing frame then
gave 32/32 correct labels. These are CLI extraction results, not actual
player scrubbing; the browser binary was unavailable and no GUI result
is claimed.

The new stdlib receipt requires an independently approved zero-origin
constant-frame-rate sample roster and explicit selection policy. It
computes exact rational timestamps without floating point. A legitimate
no-frame result is different from missing/unavailable observation.

```sh
python -S seek_policy_receipt.py examples/seek-policy/presentation.json examples/seek-policy/snapped.json --plan-sha256 835433fdde4a893df3f0f2aaa58b54b372dbd797a0ae1c510703fdf1916af7fa
```

The supplied ordinary seek capture is rejected under this presentation
contract; the snapped capture passes. The helper `select` can return the
exact start timestamp for extraction; callers must honor the rational
timestamp (the native controls use exactly representable 10 fps times).
This does **not** apply unchanged to variable-rate media, nonzero origins,
complex/multi-edit lists, or arbitrary timebase rounding. Reproduce
with `python seek_policy_native.py`.
