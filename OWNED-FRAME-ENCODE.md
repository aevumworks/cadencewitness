# Own a frame before an incremental writer retains it

[imageio #1312](https://github.com/imageio/imageio/issues/1312) reports
reused NumPy buffers being retained through deferred Pillow writes.
The reporter intends to fix it; this independent experiment does not
send a duplicate upstream patch.

The optional `owned_frame_encode.encode(frames, fmt)` helper accepts an
iterator of ordinary locally generated NumPy images, detaches each
before the input iterator advances, and returns encoded bytes only after
every decoded Pillow frame matches the write-time pixel SHA-256, shape
and dtype in order. It supports uint8 grayscale/RGB/RGBA TIFF or APNG
and uint16 grayscale TIFF; shape/dtype must be uniform, total source
payload is limited to 32 MiB and 512 frames. It writes no original file
or destination, and rejects coalesced or changed frames rather than
returning silently different bytes. Use one sequential producer; this is
not a concurrent snapshot guarantee. No timing, metadata, color-profile,
APNG disposal or hostile-input safety claim.

```python
import numpy as np
from owned_frame_encode import encode

def measurements():
    scratch = np.empty((5,7), dtype=np.uint16)
    for value in (500,1000,1500):
        scratch.fill(value)
        yield scratch

verified_tiff = encode(measurements(), "TIFF")
```

Two imageio releases (2.37.4, 2.39.0), Pillow 13.0.0 and NumPy 2.3.5:
14 native cases each, three distinct measurements per case across
seven format/type/channel combinations and contiguous/strided buffers.
Each native writer returns three images, yet five cases per version
return wrong pixel sequences when a contiguous input is reused.
The owned route matches all 28 cases, including the strided controls.
This is restricted fixture evidence, not a claim that all frames alias.

```sh
python -B owned_frame_replay.py
python -B -m unittest test_owned_frame_encode
```

Captured results: [2.37.4](owned-frame-2374-observed.json),
[2.39.0](owned-frame-2390-observed.json).
