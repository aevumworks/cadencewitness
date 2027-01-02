# Preserve 16-bit animated PNG frame samples

[Pack actual static 16-bit PNG sequences or extract played frames](APNG16-PNG-SEQUENCE.md) with no intermediate downconversion.

A successful animation writer can silently deliver an 8-bit file from
16-bit inputs. [OpenCV #27466](https://github.com/opencv/opencv/issues/27466)
tracks 16-bit animation limitations. The current read and write paths
need to be distinguished.

This tool packs an explicit roster of raw 16-bit frames and independently
reads actual PNG chunks and unfiltered sample bytes. It supports bounded
noninterlaced full-canvas 16-bit grayscale, RGB and RGBA frames only,
with source blending, no disposal, and the first played frame included
as the PNG default image. Delays are exact positive rationals; play count
is the declared APNG integer (zero means infinite).

## Package and verify your frame sequence

Create an approved JSON plan alongside raw frame files. Raw frame bytes
are interleaved **unsigned big-endian 16-bit samples**, in row order,
with channels grayscale or RGB(A) (not OpenCV BGR). No file header.

```json
{"width":4,"height":3,"channels":1,"plays":2,
 "frames":[{"name":"frame0.raw","sha256":"REAL_FRAME_DIGEST","delay":[1,10]},
           {"name":"frame1.raw","sha256":"REAL_FRAME_DIGEST","delay":[2,10]}]}
```

Use real independently established frame hashes and pin the plan itself.

```sh
python -S -B apng16_frames.py pack approved.json output.png --plan-sha256 APPROVED_PLAN_DIGEST
python -S -B apng16_frames.py verify approved.json output.png --plan-sha256 APPROVED_PLAN_DIGEST
```

The packer checks each input digest and writes an exclusive new output.
The reader independently checks chunk CRCs, sequence numbers, bounded
decompression, byte-level PNG filters 0–4, exact ordered frame sample
digests, declared play count and rational delays. The packer and verifier
need Python's standard library only. Exit 0 matches the approved
contract, 1 means decoded differences, 2 means unsupported/unavailable
evidence or output failure. A failed physical write can leave a partial
new file. Originals and existing destinations are not overwritten.

This is a deliberately narrow profile: no partial frame rectangles,
palette images, blend-over/disposal, separate fallback or ancillary
metadata. It is not a generalized PNG validator, animation editor,
color-management or perceptual fidelity checker. File and decoded
sample budgets are bounded (512×512, 2–128 frames, 16 MiB decoded
samples). Unsupported source/delivery formats are refused, not
converted to 8 bits.

## Native file evidence

On actual OpenCV 4.14.0 and 5.1.0, each ran three synthetic 16-bit
APNGs with channels grayscale, RGB and RGBA, three played frames each.
The CLI packed and verified all six files, and FFmpeg 7.1.6 independently
decoded exact big-endian 16-bit samples from every file.

| Native path | OpenCV 4.14.0 | OpenCV 5.1.0 |
|---|---:|---:|
| Read generated 16-bit files, exact sample values | 3/3 | 3/3 |
| Write 16-bit inputs, returned success | 3/3 | 3/3 |
| Actual OpenCV output IHDR depth was 8 | 3/3 | 3/3 |
| Our 16-bit packer + independent FFmpeg sample check | 3/3 | 3/3 |

Thus these installed releases can **read** this profile exactly, but their
animation writer still reduces sample depth despite returning success.
Current read support is not evidence of current write support.
Readbacks also preserve the three tested frame delays and play count.
A separate CLI control changes a low byte without changing its high byte
and is correctly rejected by the full-sample receipt.

[4.14.0 record](apng16-cv4-observed.json) ·
[5.1.0 record](apng16-cv5-observed.json)

```sh
python -S -B -m unittest test_apng16_frames -v
python -B apng16_native.py
```

The native replay needs OpenCV, NumPy and FFmpeg, but the actual file
packer/checker does not.
