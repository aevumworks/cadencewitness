# Identical WebP animation subframes can produce different playback pixels

A sprite recipient needs the composited display frames, not merely
the compressed tiles or their timing. The
[WebP animation container specification](https://developers.google.com/speed/webp/docs/riff_container#animation)
defines the ANMF blend bit separately from disposal.

```sh
python -m pip install Pillow==13.0.0
python webp_blend_replay.py
python -m unittest test_webp_blend_replay -v
```

Actual Pillow 13.0.0 / libwebp 1.6.0 encodes a two-frame, lossless 4×2
animation. Frame 1 is opaque red, frame 2 updates a 2×2 tile at
(2,0). A strict fixture-specific RIFF inspection reads the ANMF
geometry, flags and inner encoded chunks. The test creates two
variants from the same native encoder output, editing **only** bit 1
of the second frame flag (alpha-over versus replace). The resulting
files differ at exactly one byte, with all encoded subframe payloads,
geometry, delays and loop declaration preserved. No external
webpmux program is needed for this controlled fixture.

| Second tile | Compose alpha-over | Replace rectangle |
| --- | --- | --- |
| Transparent checker tile | RRRB / RRBR | RR·B / RRB· |
| Opaque blue tile | RRBB / RRBB | RRBB / RRBB |

R and B denote opaque red and blue; · is zero alpha (RGBA 0,0,0,0).
The first frame remains identical in both cases. Both report 40 ms
and 70 ms durations, timestamps 0 and 40 ms and loop value 2.
The test parses the exact inner VP8L payloads from each ANMF and
rewraps them as standalone still images; the checker/opaque tile
pixels are identical across variants. Native Pillow playback
returns two newly transparent pixels under replace, not under
alpha-over. This establishes the scoped compositor difference
even when the tile and timing evidence agree.

The standalone and animation observations both use libwebp; they
are distinct observations, not independent codec implementations.
This is a valid authored control, not evidence that a particular
browser or export tool changed the flag, nor a universal WebP
validator. Actual playback timing, color management and partially
transparent blends are outside this test.

## Actual conversion control: enable alpha before coalescing

The same authored animations were also decoded and composited by
ImageMagick 7.1.1-43 Q16 (Linux). Its native
[`-coalesce`](https://imagemagick.org/script/command-line-options.php#coalesce)
and [`-alpha`](https://imagemagick.org/script/command-line-options.php#alpha)
options can be ordered differently. These are output observations,
not an inference about a particular ImageMagick implementation defect.

```sh
python webp_imagemagick_replay.py
python -m unittest test_webp_imagemagick_replay -v
```

For both blend declarations and both checker variants, the replay
requests a raw RGBA8 stream of the fully coalesced frames. It verifies
the actual 64-byte frame roster and compares every RGBA byte to the
prior Pillow animation observation.

| Native ImageMagick option order | Transparent checker, alpha-over | Transparent checker, replace | Opaque controls |
| --- | --- | --- | --- |
| `-coalesce` | exact | two pixels opaque | exact |
| `-alpha on -coalesce` | exact | exact | exact |
| `-coalesce -alpha on` | exact | two pixels opaque | exact |
| `-background none -coalesce` | exact | two pixels opaque | exact |

Both affected pixels are (2,0) and (3,1) of the second frame. The
raw output turns expected transparent black into opaque black.
Enabling alpha before coalescing preserves the expected transparency
in all four authored cases; setting the background alone or enabling
alpha afterward does not.

For an intended alpha-preserving conversion, try the explicit
order in a fresh output folder and check the actual images:

```sh
magick input.webp -alpha on -coalesce output-%03d.png
```

This is a local, exact fixture observation of one particular tool build,
not a guarantee that this command is appropriate for all WebP assets or
all versions. The independent Pillow native fixture is still required
in CI; the ImageMagick-specific check is optional and version-scoped.
Neither check infers actual browser playback or partially transparent
compositing behavior.
