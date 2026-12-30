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
