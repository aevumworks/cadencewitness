# A correct transcript is not complete segmented caption delivery

[RFC 8216 §3.5](https://www.rfc-editor.org/rfc/rfc8216.html#section-3.5)
requires every WebVTT segment to carry cues whose display overlaps that
segment, preserving each complete cue interval. The MPEGTS map uses a
33-bit, 90 kHz clock.

A two-segment synthetic example crosses the wrap. The approved cue A
spans 0.750–1.250 s and must be carried in both one-second segments;
cue B starts at 1.500 s. Both have the same authored text but different
approved IDs. The actual CLI checks six local sidecar controls:

| Delivered sidecars | Verdict |
|---|---|
| Complete cue records in both segments | Match |
| Boundary copy omitted, logical A/B roster unchanged | Missing A in second segment |
| Boundary copy clipped at 1.000 s | Changed interval |
| Second LOCAL anchor set to zero | Changed intervals |
| Second MPEGTS mapping shifted | Changed intervals |
| Both physical segments correct but logical roster deduplicated by text | Lost logical cue |

At a modeled fresh access at 1.100 s, only the second segment is
available. The missing-copy variant therefore has no A, while the
clipped copy still has A but an incorrect full interval. These are
synthetic sidecar/clock checks, not browser, player seek, or HLS encoder
measurements.

```sh
python -O -S -B -m unittest test_hls_vtt_receipt -v
python -S -B hls_vtt_receipt.py plan.json observed.json --require-plan-sha256 APPROVED_PLAN_SHA256
```

The independently pinned JSON plan contains `origin` (initial absolute
33-bit PTS), `segments` (explicit contiguous relative [start,end] tick
ranges keyed by ID), `cues` (expected [start,end,text] keyed by authored
ID), and `probe` (relative tick). Observations contain `segments`
(ID to complete WebVTT text) and an independently captured `logical_ids`
list. The checker unwraps each map nearest its trusted segment start,
then compares exact half-open intervals and full text. It accepts only
a short contiguous sequence, explicit timestamp map, bounded LF
WebVTT with unique authored cue IDs, millisecond timestamps and
one-line text; cues must lie within the declared sequence. No
discontinuities, inferred durations, markup interpretation, playlist
fetching, arbitrary file paths or player claims. Missing evidence,
unsupported grammar or wrong approval pin return 2; known difference (including missing declared segments) 1;
matching selected declarations 0. See fixture literals in
[test_hls_vtt_receipt.py](test_hls_vtt_receipt.py).
