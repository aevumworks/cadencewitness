# Verify converted RGB against a separately approved reference

A native video packet or YUV sample hash does not establish that a declared
color interpretation produces the expected RGB. The existing
[color declaration receipt](COLOR-METADATA-RECEIPT.md) checks metadata; this
additional narrow check compares actual converted RGB24 bytes against an
independently authored RGB reference with an explicitly approved per-channel
absolute tolerance.

Actual local FFmpeg/ffprobe 7.1.6 created a one-frame 32×16 FFV1/yuv444p
Matroska clip from eight fictional RGB tiles, with BT.601 or BT.709 matrix
and limited or full range. For each of four starting interpretations, four
stream-copy relabels were created. All 16 kept decoded native YUV bytes
identical to their respective starting video; stream declarations were
checked independently. The unchanged matrix and range controls all
matched the authored RGB within 1–2 channel levels. The twelve mismatched
declaration copies exceeded the approved tolerance of 3 (maximum error
17–52 channel levels). This is an intentionally changed metadata case,
not an FFmpeg bug claim, actual calibrated display measurement, or proof
of universal player behavior. See [recorded native cases](decoded-rgb-observed.json).

Given a trusted, independently approved single RGB24 image and an actual
converted single-frame raw RGB24 file of the same exact dimensions:

```sh
python -I -S decoded_rgb_receipt.py approved.rgb observed.rgb --width 32 --height 16 --tolerance 3 --source-sha256 APPROVED_DIGEST
```

The receipt requires the exact byte roster, reports maximum absolute
channel error and violating channel/pixel counts, and never modifies files.
Exit 0 accepted, 1 mismatch, 2 invalid or unavailable evidence. 64 MiB
maximum, width/height 1–8192; no gamma, ICC, HDR, chroma siting, visual
perceptual metric, actual display color grading, rotation, timestamps,
or arbitrary multi-frame support. For actual video, select the correct
frame explicitly and derive observed RGB through your approved conversion
path. The tolerance belongs to the source contract, not a generally
recommended color tolerance. No external recording or audio.

The full native replay can be run locally with trusted FFmpeg/ffprobe:
`python -S -B decoded_rgb_native.py`. Hosted native tests require all sixteen
YUV-copy controls and four exact-declaration RGB controls; detailed wrong
declaration error values are recorded observations, not asserted across
every FFmpeg release.

## Restore explicitly approved matrix/range declarations, without re-encoding

For a known single-frame, single-video-only FFV1/yuv444p Matroska fixture,
the new stage path can restore an explicitly approved matrix/range.
It never determines a "correct" color from pixels alone. A separate trusted
source plan must bind the candidate file hash, original YUV444p bytes hash,
independent raw RGB24 reference hash, dimensions, intended declarations
and an exact channel tolerance. For example, use a plan with these keys:

```json
{
  "source_sha256":"<approved candidate file digest>",
  "rgb_sha256":"<approved authored RGB24 digest>",
  "yuv_sha256":"<approved original YUV444p digest>",
  "width":32,"height":16,
  "color_space":"bt709","color_range":"tv","tolerance":3
}
```

Provide the separately pinned plan digest before staging:

```sh
python -S -B decoded_rgb_stage.py approved.json candidate.mkv approved.rgb new.mkv --plan-sha256 APPROVED_DIGEST
```

The stage admits only FFV1/yuv444p, at most 2048×2048, one frame and one
fully declared video packet in a video-only Matroska source of at most
16 MiB. It stream-copies into a private sibling directory, checks the
approved declarations, exact one-packet data SHA/timing/time base,
unchanged YUV samples, and independently decoded RGB channel errors,
then rechecks input pins and publishes via a new-only hard link.
No existing destination can be replaced. Use only trusted input and
controlled paths; not a sandbox or adversarial filesystem transaction.
Exit 0 published, 2 refused. This is not a general remux tool for multi-frame,
audio, HDR or unsupported codecs, nor a color management or grading solution.
Any original media with incorrect underlying YUV is outside this scope.

The native test restores the twelve deliberately mislabeled captures from
the previous four-way matrix/range experiment. All twelve were accepted
under the previously approved RGB tolerance and unchanged native packet
and YUV evidence. Refusals cover a wrong source, RGB and YUV pin, an
incorrect target range and an existing output. One separate actual CLI
trial restored a BT.709 limited declaration and produced RGB error 1,
with no sample or packet change. Only invented, silent video is involved.

```sh
python -S -B -m unittest test_decoded_rgb_stage
```

## Download the standalone visual reference trial

[Download the 7 KiB RGB kit](decoded-rgb-kit.zip). It contains the actual
approved, wrong and restored RGB data plus nearest-neighbor PNG previews
of those exact buffers (not measurements of a physical display), a fictional
one-frame candidate MKV, approved typed plan, and both scripts. The two
captured RGB receipts run with Python only. Optional native restoration
requires FFmpeg and ffprobe, and an independent stage test checks exact
packet and YUV identity and rejects replacement. Extract to an empty
directory and see README.md.
