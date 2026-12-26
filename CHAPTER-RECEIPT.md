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
