# Transparent VP9 WebM: compare actual decoded alpha

A WebM's alpha declaration is not a guarantee that every decoder
returns transparency. This is documented behavior, not a new codec bug:
[current FFmpeg native VP9 source](https://ffmpeg.org/doxygen/trunk/vp9_8c_source.html)
warns about unsupported WebM alpha side data and recommends libvpx.

## Native, reproducible observation

`python -m unittest test_vp9_alpha_review -v` uses actual FFmpeg 7.1.6
and local libvpx-vp9 to encode two authored 16×16 silent planar
`yuva420p` frames losslessly, one fully opaque and one with three
distinct alpha values. Both containers report `yuv420p` plus
`alpha_mode=1`. Decode each with explicitly selected native `vp9` and
`libvpx-vp9`, requesting the same planar format without autorotation.
No RGB range conversion is involved in the alpha-plane comparison.

| Fixture | Native alpha counts (0 / partial / 255) | libvpx alpha counts | Different pixels |
| --- | --- | --- | ---: |
| Mixed | 0 / 0 / 256 | 64 / 128 / 64 | 192 |
| Opaque | 0 / 0 / 256 | 0 / 0 / 256 | 0 |

The libvpx plane matches the independently authored alpha bytes exactly
(including partial alpha value 128). The native output's color planes
also matched in this controlled experiment; the missing information is
in transparency. The mixed case and opaque control share the same
container declarations, so declaration alone establishes neither
their alpha content nor decoder agreement.

## Review a local animation asset

```sh
python vp9_alpha_review.py overlay.webm
```

The read-only tool compares **only the first decoded frame** in the
two named decoders, forcing 8-bit planar output. It reports alpha
hashes, transparent, partial, opaque counts and pixel disagreement.
It accepts trusted local single-video-stream VP9 WebM/Matroska inputs
up to 100 MiB, even dimensions and at most 4096×2160 pixels, declared
8-bit 4:2:0 formats. Both decoders and FFprobe must be installed.
Exit 0 means observed alpha agrees, exit 1 means disagreement, and
exit 2 means review unavailable. A fully opaque first frame may still
be intentional or have lost alpha before delivery; agreement does not
prove an approved source was preserved. It does not validate later
frames, RGB, alpha blending, browser playback, or untrusted inputs.
