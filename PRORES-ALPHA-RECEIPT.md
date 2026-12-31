# ProRes 4444 profile is not proof of alpha delivery

Editing/export pipelines may accept a ProRes 4444 file yet deliver
an opaque image. Actual local FFmpeg 7.1.6 encodes four two-frame
synthetic clips with the same visible input RGB and controlled alpha.
No external imagery, audio, or player is involved.

| Native delivery | Reported profile | Decoded alpha | Exact 8-bit | ±1 alpha |
|---|---|---|---|---|
| alpha_bits=0 | 4444 | absent | reject | reject |
| alpha_bits=8 | 4444 | present | reject | pass |
| alpha_bits=16 | 4444 | present | reject | pass |
| later alpha deliberately altered | 4444 | present | reject | reject frame 1 |

Both present-alpha good controls varied from the independently
approved original 8-bit samples by at most 1 unit. The altered
later frame's maximum error was 244. Matching codec/profile or first
frame is not enough; the tolerance is an explicit caller choice,
not inferred from the output.

```sh
python -S -B -m unittest test_prores_alpha_receipt
# Native repeat using installed FFmpeg with prores_ks:
python -B prores_alpha_replay.py
PRORES_ALPHA_NATIVE=1 python -B -m unittest test_prores_alpha_receipt
```

For an approved packed RGBA8 frame sequence with explicit dimensions,
this CLI decodes the actual delivered ProRes 4444 first video track
through FFmpeg's alphaextract to gray8 and checks all frame ordinals.

```sh
python -B prores_alpha_receipt.py source.rgba delivered.mov --width 16 --height 16 --tolerance 1 --require-source-sha256 APPROVED_HEX
```

Exit 0 matches, 1 differs, 2 unavailable. Missing/extra decoded
frames, missing alpha, and later changes fail. This proves only
8-bit alpha delivery under the specified FFmpeg decode path and
tolerance; no color, premultiplication, timing, higher-bit alpha,
player display or full container validation. Trusted local input
only. Files are unchanged.

## Large-frame comparison

The comparison admits frames up to 9 million pixels under the existing
64 MiB approved-source limit. Equal 65,536-byte alpha blocks are
skipped; differing blocks retain exact individual errors, frame order
and tolerance. A synthetic 3,840×2,160 single-frame alpha comparison
with a one-unit and a two-unit change identifies the latter at
tolerance 1. This is a 4K comparison, not a real 4K codec benchmark.

For the local sparse-change 4K benchmark, the earlier scalar
full-frame error list and the block implementation both report one
mismatching pixel with max error 2. Traced additional Python memory
fell from about 78.7 MB to 8.5 MB; elapsed comparison time in that
particular run fell from 0.99 s to 0.016 s. Dense differences and
codec decoding have different costs.

```sh
python -S -B -m unittest test_prores_alpha_blocks
```
