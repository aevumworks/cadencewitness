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
