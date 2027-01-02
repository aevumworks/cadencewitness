# Pack 16-bit PNG render sequences and extract their frames

The [exact APNG frame packer](APNG16-FRAME-DELIVERY.md) accepts raw
16-bit sample bytes. This companion accepts familiar static 16-bit
PNG files directly, avoiding an intermediate raw-file conversion that
could accidentally drop the low bits.

## Pack or verify a source PNG sequence

Put a JSON plan next to your source files. Each hash pins the **actual
static PNG file**, not just the displayed image.

```json
{"format":"png16-sequence-v1","width":4,"height":3,
 "channels":1,"plays":2,
 "frames":[{"name":"frame0.png","sha256":"ACTUAL_FILE_DIGEST","delay":[1,10]},
           {"name":"frame1.png","sha256":"ACTUAL_FILE_DIGEST","delay":[2,10]}]}
```

Record the approved plan's SHA-256 separately.

```sh
python -S -B apng16_png_sequence.py pack approved.json animation.png --plan-sha256 APPROVED_DIGEST
python -S -B apng16_png_sequence.py verify approved.json animation.png --plan-sha256 APPROVED_DIGEST
```

The packer reads and unfilters the approved native PNG samples directly,
then checks the actual APNG against their exact sample digests, ordered
rational delays and play count. Equivalent rational delays are reduced
to a canonical numerator and denominator at packaging.

## Extract a pinned APNG into separate PNGs

```sh
python -S -B apng16_png_sequence.py unpack animation.png new-frames --source-sha256 SOURCE_DIGEST
```

This emits static 16-bit PNGs and generated-sequence.json, a **derived
roster, not independent approval**. The tool verifies every actual file
and the semantic round-trip before returning; the reported generated
plan hash can be used for a later round-trip into a new output APNG.
Canonical APNGs created by this tool round-trip byte-for-byte in the
tested cases. Other encoders' compression and equivalent delay
representations need not have identical container bytes.

Both the packer and extractor are dependency-free and require a new
destination. Neither overwrites the originals or an existing output.
The verifier returns exit 0 for matching samples and playback
declarations, 1 for a mismatch, 2 for unsupported/unavailable evidence
or failed writes. A failed I/O operation may leave partial new output.

Scope is the same deliberately narrow profile: bounded noninterlaced
16-bit grayscale, RGB or RGBA static frames with no ancillary chunks,
same canvas geometry, source-only full-canvas APNG, no disposal,
separate default or metadata/color-management fidelity claim. A static
PNG with an ancillary chunk is refused rather than silently stripping
metadata. Source names are explicitly listed and locally pinned.

## Actual file round-trips

Two installed OpenCV versions (4.14.0 and 5.1.0) each wrote nine
actual static PNGs (three frames each of gray, RGB, RGBA) as 16-bit
source input. Native source samples matched the explicit arrays. The
CLI packed all six animations and FFmpeg independently decoded exact
16-bit big-endian samples. We extracted all 18 frames back to PNG;
actual OpenCV static reads returned the identical native samples.
All six canonical APNGs repacked byte-identically, with original
static files unchanged. No application render-color claim.

[4.14.0 result](apng16-sequence-cv4-observed.json) ·
[5.1.0 result](apng16-sequence-cv5-observed.json)

```sh
python -S -B -m unittest test_apng16_png_sequence test_apng16_frames -v
python -B apng16_png_sequence_native.py
```

Native comparison uses OpenCV, NumPy and FFmpeg; the CLI itself uses
only Python's standard library.
