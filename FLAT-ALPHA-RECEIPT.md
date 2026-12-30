# Clamping alpha alone does not prove a clean composite edge

[MoviePy #2649](https://github.com/Zulko/moviepy/issues/2649)
reports dark edges when rotating a light masked clip over a light
background. The actual source at
[211e4b15](https://github.com/Zulko/moviepy/commit/211e4b15f6ce4f34a6a9efbfff40590e43a68f77),
OpenCV 5.1.0 and NumPy 2.3.5, generated 216 synthetic composites:
six rotation angles, three interpolation modes, four pairs of solid
foreground/background colors and three computations.

The control's foreground has a constant straight RGB color at every
covered pixel. Its alpha is the native rotated mask clamped to [0,1].
The independent reference is a positioned convex blend of that mask,
foreground and background. It is **not** a general alpha-aware rotation
algorithm or a claim that an arbitrary image has a constant color.

| Path (each interpolation, 24 cases) | Invalid alpha | Outside color bounds | Pixel difference > 1 |
|---|---:|---:|---:|
| Native bicubic | 16 | 16 | 16 |
| Native bilinear | 0 | 8 | 16 |
| Native nearest | 0 | 0 | 0 |
| Bicubic, clamp mask only | 0 | 12 | 16 |
| Bilinear, clamp mask only | 0 | 8 | 16 |
| Nearest, clamp mask only | 0 | 0 | 0 |
| Constant-foreground control, all 3 modes (72 cases) | 0 | 0 | 0 |

The independent reference uses the approved valid mask and constant
colors, not the renderer's resulting RGB. Our new receipt reproduced
every count of changed pixels and out-of-range pixels. A valid alpha
range alone did not ensure correct edges. These observations concern
fictional flat-color RGB examples, not every photograph, video codec,
color space or compositor.

## Verify a delivered flat overlay

For this narrow case, approve a JSON plan and hash it independently:
```json
{"frame":[200,200],"mask":[60,60],"offset":[70,70],"foreground":[240,240,240],"background":[250,250,250],"mask_sha256":"APPROVED_MASK_SHA256","tolerance":1}
```

The approved mask is a raw row-major little-endian IEEE float32 array
with all values finite in [0,1]. The delivered frame is raw row-major
RGB8 (RGB24), no headers. The offset is the mask's top-left pixel
within the frame; the entire mask fits within the approved frame.
Supply the actual SHA-256 digests instead of placeholders.

```sh
python -S -B flat_alpha_receipt.py approved.json alpha.f32le delivered.rgb --require-approved-sha256 APPROVED_SHA256
```

The independent checker compares every RGB channel to the reference
straight-alpha blend and rejects a mismatched plan, mask, shape or
pixel value outside the approved 0- or 1-code-unit tolerance. Pixels
outside the placed mask must match the approved background. It reports
counts and maximum channel error without printing pixels or creating
images. Exit 0 matches, 1 differs, 2 unavailable.
The checker does not certify mask generation, rotation geometry,
linear-light conversion, arbitrary foreground images or video timing.
Max 4,194,304 pixels. Inputs are read-only.

```sh
python -S -B -m unittest test_flat_alpha_receipt
# With the stated native MoviePy/OpenCV dependencies installed:
python -B moviepy_flat_alpha_replay.py
```

[Recorded native outcomes](flat-alpha-observed.json) contain only
synthetic color values, masks' numeric ranges and counts.
