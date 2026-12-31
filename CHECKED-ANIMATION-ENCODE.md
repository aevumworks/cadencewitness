# Validate animation options before encoding

An animated PNG may write a partial header before rejecting an invalid
per-frame option list; overlong lists may silently ignore extra duration or
disposal values. An APNG default image is an untimed poster, so its option
list must have one fewer value than its displayed image count.

The bounded adapter validates exact per-frame options **before** encoding,
then encodes user-supplied single-frame RGBA images to a memory buffer and
returns bytes only if decoded frame count, poster flag and milliseconds
match the explicit plan. It requires positive whole milliseconds, with
multiples of 10 for GIF, same-size canvases, 2–128 images, and a bounded pixel
budget. It does not write files, guarantee equivalent disposal/pixel
semantics, or publish output.

```python
from checked_animation_encode import encode_checked
# three explicit timed images, no destination file is touched
encoded = encode_checked(frames, "GIF", [100, 120, 140])
# APNG poster plus two timed images:
encoded = encode_checked(poster_and_frames, "PNG", [100, 120], default_image=True)
```

[Pillow issue #11198](https://github.com/python-pillow/Pillow/issues/11198)
motivated a distinct delivery experiment (no upstream patch). Pillow 12.2.0
and 13.0.0 each ran 47 synthetic GIF/APNG/WebP/AVIF option cases: 27 short
lists raised, including 15 APNG cases that left bytes in the memory buffer.
Ten overlong lists returned successfully; ten exact lists encoded and
matched decoded timelines. The adapter refused all 37 wrong-cardinality
cases and refused a GIF whose identical frames were coalesced. These
measurements do not establish a general animation quality guarantee.

```sh
python -B checked_animation_encode_replay.py
python -S -B -m unittest test_checked_animation_encode
```
