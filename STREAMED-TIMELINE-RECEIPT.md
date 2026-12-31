# Compare long decoded frame sequences with bounded hash-text memory

The existing `timeline_receipt.py` CLI now compares completed FFmpeg
framehash outputs using file-backed scratch streams instead of capturing
two complete hash documents and their parsed hash lists in Python memory.

```sh
python -B timeline_receipt.py approved.mp4 delivered.mp4 --require-stream-duration
```

The report format and exact PTS/content verdicts are unchanged. Both
native hash streams are read fully and matched against their corresponding
exact FFprobe timestamp grids, even after the first unequal decoded hash.
This prevents a truncated or invalid tail from becoming a mere content
mismatch. The offset-run report is computed only for matched ordered
decoded-frame identities. It does not infer real playback equivalence
from frame count or duration alone.

The earlier materialized `read_video` and `compare` Python interfaces
remain available. File-backed scratch consumes disk proportional to the
hash text size; FFprobe's exact timestamp lists, result offsets and
native decoding memory are separate, so total memory is not constant.
No original media file is modified.

## Measured hash-text acceptance

```sh
python -S -B benchmark_streamed_timeline.py
python -S -B -m unittest test_streamed_timeline_receipt
```

Actual local benchmark on two 50,000-row synthetic framehash streams
and exact rational timestamp lists. The second half of the candidate
is shifted by exactly 1 ms; all frame hashes match. Both paths report
the identical 25,000-shifted-frame interval. Python tracemalloc peak
additional allocation was 37,050,865 bytes materialized versus
27,263 bytes streamed, approximately 99.93% lower; one measured pass
took 1.295 s versus 0.361 s (about 3.6×). This excludes creation/storage
of input timestamp lists, file-backed scratch space, and native media
decoding, and is not a claim about total FFmpeg memory or end-to-end
speed.

[Captured benchmark](streamed-timeline-observed.json). Native FFmpeg
integration tests generate only invented colored test patterns:
identical video, changed color content, and one-frame-short candidate.
All three compare equal to the original materialized receipt. Additional
tests refuse late-invalid evidence after an early content difference.
