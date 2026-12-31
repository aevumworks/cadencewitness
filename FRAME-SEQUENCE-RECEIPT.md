# A successful video encode can omit numbered source frames

The [FFmpeg image2 demuxer documentation](https://ffmpeg.org/ffmpeg-formats.html#image2)
requires successive indices after the first matched file. Its default
first-file search spans five indices. Neither behavior is an assertion
that the input contains the independently intended number of frames.

## Actual silent fixture

`python -m unittest test_frame_sequence_receipt -v` creates six distinct
16×16 PPM color frames, encodes with actual FFmpeg 7.1.6 at 25 fps using
`-start_number 1 -i frame_%03d.ppm -an -c:v ffv1 -pix_fmt bgr0`, then
compares decoded frame hashes and exact FFprobe timestamps against the
complete encode. No original media, audio or other assets are fetched.

| Input indices | FFmpeg exit | Decoded source identities | Inventory receipt |
| --- | ---: | --- | --- |
| 1, 2, 3, 4, 5, 6 | 0 | 1–6 | Pass |
| 1, 2, 4, 5, 6 | 0 | 1, 2 | Missing 3 |
| 2, 3, 4, 5, 6 | 0 | 2–6, starting at PTS zero | Missing 1 |

Setting `-start_number_range 1` for the leading-gap case instead
fails before encoding. That addresses the first index, not a guarantee
of the complete intended range. These are intentionally incomplete
fixtures, not a claimed defect in FFmpeg.

## Check the intended inventory before encoding

For a locally generated frame sequence, supply the first index and
count **from your render job**, not inferred from the delivered files:

```sh
python frame_sequence_receipt.py frames --pattern frame_%04d.png --start 1 --count 240
```

This read-only check reports missing indices, empty or nonregular files
(including symbolic links), and other matching numeric names outside the
canonical expected set. It supports ordinary ASCII basename patterns
with one `%d` or `%0Nd` field (padding at most 12), nonnegative indices
up to one billion, at most 100,000 expected files and directory entries.
Unrelated filenames are ignored. Exit 0 means the declared inventory
matches; exit 1 indicates a discrepancy; exit 2 means comparison
unavailable. It does not decode or hash the images, check concurrent
changes, substitute missing frames, or prove the resulting video includes
those images. Use a separate approved output reference with
`timeline_receipt.py` to check decoded identities and timing.


## Large directory acceptance

The inventory receipt scans one directory entry at a time and records one
byte per declared index. It retains the complete missing, invalid and
unexpected lists, not just a count. On a trusted synthetic directory of
20,000 numbered one-byte files (index 100 empty, plus frame_99999.png),
the complete old and new reports were identical. Python 3.12 tracemalloc
peak additional allocation fell from 6,325,431 to 23,148 bytes (99.6%);
one untraced warm pass took 0.204 and 0.065 seconds respectively. This is
a local synthetic measurement, not a universal filesystem throughput
claim. Output lists still grow with the number of discrepancies.
The independent roster test covers 72 width/start/count combinations,
including leading zero alternatives and numeric prefix and suffix.

[NPZ frame order receipt](NPZ-FRAME-ORDER-RECEIPT.md) distinguishes named-array identity from decoded sequence order.

[Owned incremental frame encoding](OWNED-FRAME-ENCODE.md) checks pixels separately when a producer reuses its buffer.
