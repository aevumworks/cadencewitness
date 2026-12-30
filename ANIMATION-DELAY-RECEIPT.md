# Cross-format animation delay evidence

A GIF can contain every intended animation frame while playing a
different declared timeline. GIF time delays are stored in units of a
hundredth of a second; WebP uses milliseconds. This is a representation
difference, not a Pillow bug or proof of wall-clock browser timing.
See the [GIF89a specification](https://www.w3.org/Graphics/GIF/spec-gif89a.txt)
and [WebP container specification](https://developers.google.com/speed/webp/docs/riff_container#animation).

Actual Pillow 13.0.0/libwebp 1.6.0 encodes and decodes four original
opaque color frames (8×8, silent), then exports the decoded WebP
frames to GIF and APNG using the declared source delays. The existing
GIF playback capture independently reads the native frame roster and
checks the visible RGBA hashes. All delivered animation frames have
the exact same decoded pixels as the source in every comparison.

| Source delays (ms) | Ordinary GIF total drift | Cumulative GIF total drift | Max cumulative boundary error | APNG drift |
| --- | ---: | ---: | ---: | ---: |
| 17, 33, 41, 59 | −20 ms | 0 ms | 3 ms | 0 ms |
| 16, 16, 16, 16 | −24 ms | −4 ms | 4 ms | 0 ms |
| 10, 20, 30, 40 | 0 ms | 0 ms | 0 ms | 0 ms |
| 24, 24, 24, 24 | −16 ms | +4 ms | 4 ms | 0 ms |
| 1, 9, 10, 11 | unavailable (missing first delay) | unavailable | unavailable | 0 ms |

All five APNG profiles preserve source delays in this native test.
The ordinary GIF truncates the selected nonrepresentable individual
delays. E.g. the 64 ms four-frame source becomes 40 ms (−24 ms)
whereas cumulative quantization produces 20,10,20,10 ms (60 ms).
The quantization algorithm rounds each cumulative boundary to the
nearest 10 ms, with ties rounded up; on a representable valid schedule,
each cumulative error is at most 5 ms. It refuses if that schedule
would assign a zero/<10 ms or overly large delay. It is not a general
constrained optimizer and does not guarantee equivalent playback.

```sh
python -m pip install Pillow==13.0.0
python -B animation_delay_replay.py
python -B -m unittest test_animation_delay_receipt
```

Given independently approved positive integer millisecond delay arrays
in JSON, compare captured declared delays or plan a GIF schedule:

```sh
python -S -B animation_delay_receipt.py approved.json observed.json
python -S -B animation_delay_receipt.py approved.json --quantize-gif
```

Both commands only read their inputs. Missing native delay is
unavailable (exit 2), not silently zero; differing known timeline
returns 1. A schedule is an explicit proposal rather than a claim of
exact match or a write command. For actual exports, verify both
decoded identities and final declared delays; loop-count semantics
and player minimum-delay clamping are outside this scoped test.
No external assets or music used.

[Actual native observations](animation-delay-observed.json)

## Verify an actual delivered animation file

For trusted small local opaque animated WebP, GIF, or APNG (included
default frame only), independently pin the approved source bytes and
compare its decoded frame roster with the received file:

```sh
python -B animation_delivery_receipt.py source.webp received.png --require-source-sha256 APPROVED_SHA256 --mode exact
python -B animation_delivery_receipt.py source.webp received.gif --require-source-sha256 APPROVED_SHA256 --mode cumulative-gif
```

The first requires identical ordered RGBA frames, canvas and exact
declared millisecond delays. The second explicitly accepts the
nearest cumulative GIF schedule **only** for GIF output, with the
same pixel roster; it separately reports whether original delays
match exactly and the source boundary drift. It never treats a
quantized pass as exact timing. Unknown native delay exits 2 unless
there is a known pixel discrepancy, which exits 1. Both inputs
remain unchanged, and no output media is generated. Scope: 16 MiB
per file, 2–256 frames, canvas up to 1024 each dimension, at most
8M decoded pixel positions, opaque frames, integer millisecond
delays. APNG timing uses its exact rational control values; fractional
milliseconds and separate fallback are outside scope. No loop
semantics, color-managed playback, actual player time, or audio claim.

`python -B animation_delivery_trial.py` generates local fictional
files. Seven native CLI cases distinguish exact APNG, ordinary GIF,
balanced GIF exact mismatch, balanced GIF approved schedule, wrong
pixel order, missing delay, and wrong destination format. All source
and delivered fixture hashes remain unchanged.
[Recorded trial](animation-delivery-observed.json).

## Positive bounded GIF schedule when nearest rounding refuses

An opt-in constrained policy retains every frame and first selects the
nearest feasible final duration (ties round up). GIF frames must each
receive 1–65,535 centiseconds, so the feasible total is clamped to
`[frame_count, 65535 * frame_count]` ticks. Among schedules with that
fixed total, it minimizes the maximum absolute cumulative boundary
error in integer milliseconds. Forward reachable tick intervals remain
contiguous; integer binary search finds the smallest feasible error band,
then backward reconstruction produces a deterministic schedule. This is
an exact minimax result **conditional on the selected final duration**,
not a wall-clock player guarantee.

| Approved (ms) | Constrained plan (ms) | Final drift | Maximum error |
|---|---|---:|---:|
| 1, 19, 20 | 10, 10, 20 | 0 ms | 9 ms |
| 1, 9, 10, 11 | 10, 10, 10, 10 | +9 ms | 10 ms |
| 655349, 1, 655350 | 655340, 10, 655350 | 0 ms | 9 ms |

All 1,331 short three-frame profiles are checked against an independent
exhaustive schedule enumeration, plus explicit maximum-delay and
256-frame controls. In a real, silent Pillow WebP-to-GIF fixture with
delays 1,19,20, the native GIF reports 10,10,20 with the same three
ordered decoded pixel hashes and zero final-duration drift. The original
strict policy still refuses this ideal-rounding case; exact timing
still does not match. Sub-10 ms delays may be clamped by actual players;
this never certifies playback equivalence.

```sh
python -S -B animation_delay_receipt.py approved.json --quantize-gif-constrained
python -B animation_delivery_receipt.py source.webp received.gif --require-source-sha256 APPROVED_SHA256 --mode constrained-gif
```

Only the explicitly requested constrained mode accepts this deterministic
plan; existing exact and cumulative-gif modes retain their semantics.
Both commands are read-only; neither generates media.
