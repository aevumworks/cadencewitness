# APNG partial-alpha OVER: compare against independent alpha, not a decoder

The [PNG Third Edition specification](https://www.w3.org/TR/png-3/)
defines SOURCE as replacement and OVER as source-over alpha compositing.
With an opaque destination, the output alpha of OVER is necessarily
opaque. With a transparent destination, it is the source alpha.

The fixture author generates original two-pixel, two-frame APNG files
using explicit control chunks and verified CRCs. The second frame changes
only the right pixel. Twelve cases cross transparent/opaque destination,
overlay alpha 64/128/192 and SOURCE/OVER. Each decoder returns exactly two
RGBA frames. Neither decoder is used to define expected alpha; the
expected alpha of both pixels comes directly from the composition rule.

Actual Pillow 13.0.0 had correct alpha in all six SOURCE cases and
different alpha in all six OVER cases. FFmpeg 7.1.6 and 7.0.2 returned
the expected alpha in all twelve each. With overlay alpha 128 over
opaque red, Pillow returned alpha 191 instead of 255; over transparent
black it returned alpha 64 instead of 128. This is a decoder/version
specific observed discrepancy, not evidence about other versions,
all APNGs, an application's export, or browser/GPU playback.
RGB code values are also recorded but no color-managed RGB equivalence
claim is made; the independent verdict is alpha only.

```sh
python -B apng_over_alpha_replay.py
python -S -B -m unittest test_apng_over_alpha
```

The replay requires Pillow and FFmpeg. Set FFMPEG to an explicit local
binary. Fixed actual captures: [system FFmpeg 7.1.6](apng-over-alpha-observed.json)
and [static FFmpeg 7.0.2](apng-over-alpha-702-observed.json).
All files are generated in a private temporary directory and discarded.

## Independent alpha-only receipt

```sh
python -I -S apng_alpha_receipt.py approved.apng delivered.rgba --source-sha256 APPROVED_DIGEST
```

The receipt parses the independently pinned APNG bytes, inflates bounded
frame tiles and reconstructs the alpha plane using all five PNG filter
predictors. It composes SOURCE and OVER alpha with integer arithmetic,
including background/previous disposal. To avoid an implicit rounding
policy, non-integral OVER alpha is refused. Scope is RGBA8 noninterlaced,
included initial frame, no extra chunks, bounded 8 million decoded
pixels. The delivered file is deliberately raw packed full-canvas RGBA8
frames in animation order (not an arbitrary image or video file). Exact
alpha and expected frame byte count are checked independently of the
native decoder; RGB, timing and full PNG validation are not reviewed.

Exit 0 exact alpha match, 1 mismatch, 2 unsupported evidence. None of
the inputs are modified. In actual tests both FFmpeg variants' 12
outputs are accepted, each paired set of Pillow outputs has six
mismatched alpha samples. The native test is separately replayed in CI.

## Stage a native decoded frame stream

```sh
python -I -S apng_alpha_stage.py approved.apng new-frames.rgba --source-sha256 APPROVED_DIGEST
```

The FFmpeg producer validates the exact source and supported alpha
profile **before** decoding, decodes a private copy of the pinned source
with one bounded pass, checks the actual full-canvas RGBA byte count
and every alpha sample against the independent receipt, then publishes
the staged output exclusively (no overwrite). Use a trusted local FFmpeg
binary; override with `--ffmpeg` if necessary. This is an alpha-verified
*raw frame stream*, not a video container, timing ledger, or verified
color-managed image delivery. It does not repair unsupported APNGs.
The test exercises all 12 native exports, existing output preservation,
and refuses the six actual Pillow OVER outputs when offered as candidate
streams against their original source.

### Replay the actual decoder outputs without either decoder

[Download the standalone kit](apng-alpha-kit.zip), extract and run
`python -I -S apng_alpha_kit_demo.py`. Twelve actual source APNG files
and 24 actual native raw decoder outputs, manifest pins, source CLIs
and a runner are included. Only Python 3.10+ is needed for the offline
receipt replay. The expected count and alpha verdict come independently
from the original source compositing controls; the manifest pins the recorded native bytes. The builder can regenerate
the source and native output fixtures for independent comparison.
