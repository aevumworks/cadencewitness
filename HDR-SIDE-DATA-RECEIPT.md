# Detect late HDR mastering and content-light declaration changes

A clip can have identical decoded 10-bit frames, exact presentation
timestamps and BT.2020/PQ stream color declarations, yet carry different
reported mastering-display or content-light levels starting midway through
the video.

An actual native FFmpeg/libx265 experiment creates original silent
64 × 64 lossless HEVC segments. Concatenating two identical four-frame
segments makes the eight-frame reference. Replacing only the metadata
profile of the second segment preserves the decoded YUV420p10le bytes and
stream color fields. The reported per-frame metadata differs starting at
decoded frame 4 (1 second):

| Delivery | Eight-frame YUV and PTS | Mastering differences | Content-light differences |
| --- | --- | ---: | ---: |
| Reference | identical | 0 | 0 |
| Second segment: peak 1000 → 4000 nits | identical | 4 | 0 |
| Second segment: MaxCLL/MaxFALL 1000/400 → 4000/1000 | identical | 0 | 4 |

In an additional four-frame control, omission of the selected metadata
does not change the YUV bytes. The reference's known declarations missing
from the received file are a difference; comparing two files without
approved declarations is unavailable, not evidence of a match.

```sh
python -B hdr_side_data_receipt.py approved.mkv delivered.mkv --field mastering --field content_light
```

The receipt compares selected first-stream (or explicit `--video-stream`
ordinal) decoded frame side data at exact rational presentation times.
It requires the timeline to match, compares complete normalized rational
mastering values and positive reported MaxCLL/MaxFALL, and identifies the
first mismatching frame and timestamp. Zero light-level information is
unknown. Missing, duplicated, invalid and out-of-budget evidence fails
closed; a known difference exits 1, fully matched exits 0, unavailable
without known difference exits 2. Optional
`--require-approved-sha256 HEX` binds the approved artifact bytes.
The bounded checker uses ffprobe only and never edits a clip.

This is a receipt of **reported** frame metadata, not proof of HDR
rendering, actual display capability, tone mapping quality, actual
captured dynamic range, or bitstream-level provenance. It cannot tell
whether a decoder inherited a prior metadata declaration. Use it with
the existing frame/timestamp and color declaration receipts.

```sh
python -B -m unittest test_hdr_side_data_receipt -v
```

The native test creates only fictional silent media and requires
FFmpeg with libx265. No external recordings are used.

## Try the complete workflow in one command

```sh
python -S -B try_hdr_delivery.py
```

No downloads or real files are needed beyond Python and FFmpeg with libx265.
The demonstration uses temporary synthetic media, checks decoded YUV equality
independently, captures a pinned contract, moves the original away and
invokes the actual batch CLI with three manifests. It succeeds only if all
three exit/status combinations match the expected classifications.
The byte sizes are measured, not fixed across encoder versions.
Missing dependencies and failed classifications produce exit 2.

## Audit a whole delivery without losing unavailable items

For a set of independently approved reference files and received videos
in separate directories, use a UTF-8 CSV with one row per delivery stream:

```csv
id,approved_path,received_path,approved_sha256,fields,video_stream
clip-001,reference.mkv,clip-001.mkv,REPLACE_WITH_APPROVED_64_HEX_DIGEST,mastering|content_light,0
```

```sh
python -B hdr_side_data_batch.py contract.csv approved-folder delivered-folder
```

Optional `--require-manifest-sha256 HEX` pins the complete CSV. Each
reference SHA-256 is required and checked before and after probing. Relative
POSIX paths are confined to separate non-overlapping roots; repeated
delivered stream identities, conflicting reference pins, linked paths
and unknown fields are refused. Reusing the same separately approved
reference for more than one delivery is allowed.

The aggregate has `matches`, `differs` and `unverified` ID lists.
A missing delivery, wrong reference pin, absent approved metadata or
unavailable probe is not silently dropped. Exit 2 takes precedence over
1 if any item is unverified, while known differences remain reported.
Exit 0 means every declared item matches. No files are written by the
checker. The batch is deliberately bounded to 32 rows and the underlying
trusted-file/frame/probe budgets.

In the actual four-item batch test, complete delivery matches, changed
mastering differs, missing and unknown-reference clips stay unverified.
Use the ID lists to investigate, not to automatically overwrite or rerender
deliveries.

## Verify the received file without sending the original reference video

If an approved reference cannot be sent to every reviewer, export only
its selected HDR declarations and exact rational frame times:

```sh
python -B hdr_side_data_contract.py capture approved.mkv --field mastering --field content_light --require-approved-sha256 APPROVED_VIDEO_HEX --out approved-hdr.json
```

This requires independently retained approved video bytes and digest,
checks the video before and after probing, refuses missing selected
reference metadata and never overwrites an existing output. It writes a
bounded deterministic JSON contract containing the approved video digest,
selected fields, stream ordinal, exact PTS values and contiguous equal
declaration runs. The eight-frame constant-HDR fixture produces a single
run instead of eight repeated metadata objects. No decoded pixels, audio
or original video bytes are in the contract.

Retain the printed contract SHA-256 independently, send the compact
contract separately, then review the delivery:

```sh
python -B hdr_side_data_contract.py verify approved-hdr.json delivered.mkv --require-contract-sha256 APPROVED_CONTRACT_HEX
```

The recipient no longer needs the original video. The contract parser
rejects duplicate keys, unknown selected declarations, malformed run
counts/coverage, changed or noncanonical timestamps and mismatched pins.
It applies the same exact-timeline and selected-declaration comparison as
the original two-file receipt. An actual fixture test captures the
reference and moves it out of its original path before verifying the
unchanged delivery and both late HDR changes. This is an independent
reference-declaration handoff, not a full-content digest or a
cryptographic signature/authentication claim. It does not prove visual
fidelity, source authorization or any property outside the selected HDR
declarations and reported presentation times.

### Batch receive using contracts instead of reference media

Store the independently pinned compact JSON contracts in a separate
directory and use the contract-only CSV schema:

```csv
id,contract_path,received_path,contract_sha256
clip-001,clip-001-hdr.json,clip-001.mkv,REPLACE_WITH_APPROVED_CONTRACT_64_HEX_DIGEST
```

```sh
python -B hdr_side_data_batch.py contract-list.csv approved-contract-folder delivered-folder --contracts
```

Fields and stream ordinal come from the pinned contract, rather than
being reinterpreted by the recipient. Each row requires the independently
retained contract SHA-256; `--require-manifest-sha256 HEX` pins the CSV.
This mode requires only one row per delivered video, permits reuse of the
same pinned contract, and reports missing or changed contract, missing
video and known metadata differences as separate outcomes. The native
four-item fixture moves the original reference directory away before
batch receipt; complete matches, changed differs, unavailable video and
missing contract remain unverified. Neither mode sends, reconstructs
or rerenders source media.
