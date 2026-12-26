# Matroska attachment receipt

A media delivery can preserve all selected video frames while losing a
separately embedded resource (for example, a subtitle font). Compare the
approved container's named attachment inventory before accepting a remux:

```sh
python3 attachment_receipt.py approved.mkv delivered.mkv
```

Exit 0 means the exact case-sensitive attachment names, declared MIME types,
reported payload sizes and SHA-256 hashes match; 1 means a difference; 2
means the evidence was unavailable or ambiguous (including duplicate names
or an empty reference inventory). Order is deliberately not part of this
contract. No attachments are extracted or written. Use small, trusted local
Matroska inputs (up to 128 MiB each, 64 attachments, 30-second probe timeout).

## Native control

`python3 -B -m unittest -v test_attachment_receipt` uses actual FFmpeg and
FFprobe. With FFmpeg 7.1.6, the same 64×64 two-frame FFV1 stream was copied
into five delivery variants. All decoded YUV bytes matched the reference:

| Attachment variant | Receipt |
| --- | --- |
| Same filename, MIME and bytes | 0 |
| Same filename, MIME and byte count; changed payload | 1 (SHA-256) |
| Same name and bytes; changed MIME | 1 (MIME) |
| Same bytes; renamed attachment | 1 (missing and unexpected) |
| Attachment omitted | 1 (missing) |

The reference payload hash is independently calculated from the source bytes.
The fixture uses synthetic text attachments, not actual subtitle fonts; this
establishes resource inventory fidelity, not subtitle rendering equivalence,
font validity, player behavior, or complete container integrity. Probe
availability depends on FFprobe exposing attachment extradata hashes.

An additional local replay attached the installed Latin Modern Mono Light
OpenType font (73,144 bytes). FFprobe reported the same SHA-256 as
`sha256sum` on the original font
(`f19451a27c178d48b99921e72ff6acf568f670bf58c71c6dd506b1f96a2d9c9e`).
Self-comparison returned 0; copying only the video stream returned 1,
identifying the missing `embedded.otf`. The font is not bundled here.
