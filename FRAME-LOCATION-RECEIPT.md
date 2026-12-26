# Which frame did the reviewer mean?

An elapsed timestamp is not a frame index. For an explicitly continuous
presentation interval with unique increasing PTS, a frame owns the
half-open interval from its presentation timestamp to the next frame's
PTS. The last interval ends at an independently declared exclusive end.
This is a narrow handoff contract, not a universal playback-time mapping.

```sh
python frame_location_receipt.py take.mkv --elapsed-ms 115 --duration-ms 240
```

The receipt identifies the source bytes by SHA-256, selected video stream
ordinal, zero-based presentation-frame ordinal, exact rational
presentation timestamp in milliseconds, and exclusive interval end.
Elapsed time is explicitly measured from the **first decoded frame PTS**,
not container time zero, browser currentTime or editor timeline time.
Repeat the same command on the received file and compare the source
digest and frame location before using the decision. The clip duration
must be independently established; the command does not infer it.
Duplicate/decreasing timestamps, missing timestamps, out-of-range
requests and an invalid last interval are errors, not nearest-frame
fallbacks. Intended for short trusted local files (up to 64 MiB);
not a general untrusted-container validator.

## Native replay

Using FFmpeg 7.1.6 (FFV1 lossless video), four original 16×16 color-coded
frames were encoded twice with time base 1/1000, first PTS 6000 ms.
The recorded PTS were [6000,6060,6120,6180] and [6000,6040,6160,6200].
The same explicit 6240 ms end was declared for the comparison; this
does not claim identical measured container durations. Both clips
decoded to exactly the original four RGB frames, with different
SHA-256 even though both were named take.mkv.

For all 240 integer millisecond points in each declared interval, the
selected frame's actual decoded RGB bytes were compared with an
independent interval oracle. The nominal-grid comparison assumed
60 ms per frame; the nearest-PTS comparison deliberately ignores
interval ownership.

| Method | Uniform take mismatches | Variable take mismatches |
| --- | ---: | ---: |
| floor(elapsed / 60) | 0 | 80 |
| nearest PTS (earlier on ties) | 87 | 97 |
| declared exact interval | 0 | 0 |

This is evidence about the declared interpretation and these generated
clips, not performance or accuracy of a browser, NLE or an automated
transcode. A real editor workflow must separately establish asset,
stream, origin, no gap/edit-list semantics and the exclusive end. Do
not silently remap a changed asset even if its basename matches.

```sh
python -m unittest test_frame_location_receipt -v
```
