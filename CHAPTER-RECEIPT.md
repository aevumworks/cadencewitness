# Chapter delivery receipt

Video packet bytes and decoded pixels can be identical while chapter
navigation is lost or changed. For a deliverable with an approved chapter
list, compare its reference media to the final mux:

```sh
python chapter_receipt.py reference.mkv delivered.mkv
```

Requires Python and ffprobe, reads local media only, no re-encoding.
Exit 0 means all chapter positions, start/end times and titles match;
1 means differences; 2 means the inventory cannot be checked (including
a reference with no chapters). Time comparison uses integer chapter
ticks times an exact rational timebase, not rounded display seconds.
Chapter IDs are intentionally not compared. A missing title is distinct
from an explicit empty title when ffprobe reports them differently.
Chapters are compared in reported order, not sorted or paired by text.

The JSON includes chapter title strings and timing; review before sharing
if they are confidential. This is not an editorial correctness check:
it cannot know whether the reference chapters are correct or if a player
renders them. It does not check other chapter tags, pixel fidelity, audio,
container duration or packet identity.

## Native remux replay

On FFmpeg/ffprobe 7.1.6 Linux, create a new lossless six-second FFV1
test-pattern source, add three fictional chapters at 0–2, 2–4 and 4–6
seconds with Chinese titles, then stream-copy four variants.

| Variant | Encoded video hash / decoded YUV frames | Chapters | Receipt |
| --- | --- | --- | --- |
| Normal remux | Same | All three exact | 0 |
| Explicit `-map_chapters -1` | Same | All three missing | 1 |
| Replace chapter title | Same | Middle title changes | 1 |
| Shift middle boundary by 500 ms | Same | First end and second start change | 1 |

These are intentionally requested metadata changes, not FFmpeg bugs.
The complete native replay generates its own temporary files, compares
packet hash, independently decoded bytes, and checks the CLI exit code:

```sh
python -m unittest test_chapter_receipt -v
```

A separate exact-time case verifies equivalent times under a 1/1000
and a 1/90000 timebase, and detects a one-tick difference. The receipt
never modifies the source.

## End-to-end: three independent delivery gates

This workflow separates what was requested, what the output means,
and whether the accepted bytes arrived intact. Use the source checkout
of each linked project, not older binary downloads.

- [BatchReceipt exact-stage](https://github.com/aevumworks/batchreceipt/tree/144f0ef3c590e4542e371037becfcc905028cedf)
  checks the declared regular-file inventory right after production.
- CadenceWitness checks the approved reference chapter inventory.
- [PackReceipt](https://github.com/aevumworks/packreceipt/tree/5a76e1385c3ba165d695dba45fca11e8a446cb69)
  freezes the accepted folder by path and SHA-256, then verifies the receiving folder.

With those two checked-out source roots alongside CadenceWitness, run:

```sh
python chapter_delivery_pipeline.py --batchreceipt ../batchreceipt --packreceipt ../packreceipt
```

The replay runs actual FFmpeg and the three command-line programs on
fictional temporary files. On Linux/FFmpeg 7.1.6 two fresh replays
produced byte-identical JSON results. Every video had identical decoded
YUV frames. Exit codes for the individual gates were:

| Controlled condition | Batch stage | Chapters | Transfer |
| --- | ---: | ---: | ---: |
| Intended output and intact delivery | 0 | 0 | 0 |
| Missing chapters before a deliberately wrong freeze | 0 | 1 | 0 |
| Approved output replaced by chapter-less remux after freeze | 0 | 1 | 1 |
| Exact approved file plus one extra hidden file | 1 | 0 | 1 |

In the second row, the byte receipt intentionally freezes the wrong
artifact only as a counterfactual to show that file equality does not
imply editorial correctness. **In a real workflow, freeze only after
both batch and chapter acceptance pass.** In the third row BatchReceipt
ran before the replacement, while the chapter and transfer receipts
evaluated the received copy. The last row copies the exact approved bytes
and changes only membership; PackReceipt explicitly detects one added
file and zero content modifications.

These are complementary checks, not evidence of complete media QC.
They do not upload, repair, or approve anything; all output is synthetic
and temporary. The replay is optional rather than part of the single-repo
unit suite because it requires two additional local checkouts.
