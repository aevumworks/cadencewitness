# CadenceWitness

[16-bit APNG frame delivery](APNG16-FRAME-DELIVERY.md): preserve actual full-canvas sample values and delays with a dependency-free packer and receipt.

[APNG partial-alpha receipt](APNG-OVER-ALPHA.md): reproduce real OVER decoding discrepancies and validate the alpha plane independently.

[Grayscale TIFF page delivery](TIFF-PAGE-RECEIPT.md): a logically identical array can conceal collapsed physical frames; verify the actual page roster and pixels.

[Gemini word annotation ledger](GEMINI-WORD-ANNOTATION-LEDGER.md): preserve exact saved word offsets and language metadata that a segment-only artifact cannot recover.

[![Actual native timed word-highlight sample](examples/gemini-word-highlight.png)](GEMINI-WORD-HIGHLIGHT.md) · [Word highlight adapter](GEMINI-WORD-HIGHLIGHT.md).

[Exact conform-cut receipt](CONFORM-CUT-RECEIPT.md): compare integer target-frame edits with cumulative rational boundaries, including same-total shifted cuts.

[![Verify timing and media receipts](https://github.com/aevumworks/cadencewitness/actions/workflows/test.yml/badge.svg)](https://github.com/aevumworks/cadencewitness/actions/workflows/test.yml)

**Same 30 Hz average. Same six gaps. Only one ordering proves a hard-spacing violation.**

[Long-video timeline memory](STREAMED-TIMELINE-RECEIPT.md): same exact decoded frame receipts using file-backed hash text.
## Try it offline

From the repository root, run the two synthetic traces together. This uses
only the Python standard library (tested on 3.12). On Windows, replace
`python3` with `py -3`. Node and a PixiJS checkout are only needed for the
optional upstream replay.

```sh
python3 -B demo.py
```

Look at `classification.verdict` for each trace: `spread` is `ambiguous`,
`clustered` is `violation`. See the [complete expected JSON](observed-demo.json).
A violation means **at least one** interval was too short, not necessarily
that you can identify which one.

Take two callback traces, in milliseconds. Give each printed timestamp a
closed ±0.5 ms error bound, and ask for a minimum gap of exactly 100/3 ms.

| Trace | Observed gaps | Result |
| --- | --- | --- |
| 1000, 1033, 1067, 1100, 1133, 1167, 1200 | 33, 34, 33, 33, 34, 33 | **Ambiguous:** a true 30 Hz sequence fits. A violating sequence fits too. |
| 1000, 1033, 1066, 1099, 1132, 1166, 1200 | 33, 33, 33, 33, 34, 34 | **Violation:** the first four gaps need 133⅓ ms, but their endpoints allow at most 133 ms. |

Averages and histograms tie. A check of each pair in isolation accepts both.
Using the printed numbers as exact timestamps would flag both. The global
check instead returns a shortest conflicting span you can verify directly.

### Try audio delivery acceptance without FFmpeg

```sh
python3 -S -B try_wav_delivery.py
```

Runs eight actual PCM WAV delivery checks using Python only. Detects exact
repeated mono samples, a same-duration sample change, wrong rate, unexpected
stereo and missing/invalid evidence. The trial generates short non-musical
diagnostic samples in a temporary folder and reads no existing media.
[Expected JSON](try-wav-delivery-observed.json) ·
[Use your own approved WAV](AUDIO-CHANNEL-REPLAY.md#a-mono-array-can-have-twice-the-intended-sample-count).

### Try actual video delivery acceptance

With Python 3.10+ and FFmpeg/ffprobe (libx265 enabled):

```sh
python3 -S -B try_hdr_delivery.py
```

Creates tiny synthetic lossless HDR videos in a temporary directory, checks
that decoded samples are identical, then tests an approved delivery,
a changed mastering declaration and missing inputs. No existing media is
read or modified. The original reference is archived away from the
review path; the compact pinned JSON contract is enough to verify the
selected declarations. Expected batch exits: **0, 1, 2**. See the
[HDR delivery guide](HDR-SIDE-DATA-RECEIPT.md).

## Check your own timestamps

Replace the numbers after `100/3` with **absolute callback timestamps**
in milliseconds from a single clock, in collection order. Do not feed in
inter-frame durations. Replace `.5` with your justified absolute error
bound and `100/3` with your required minimum gap in ms. Use 1000 / Hz only
when your cap is a hard spacing rule, not an average-rate target.

```sh
python3 -B trace.py --error-ms .5 --min-gap-ms 100/3 1000 1033 1067 1100 1133 1167 1200
python3 -B trace.py --error-ms .5 --min-gap-ms 100/3 1000 1033 1066 1099 1132 1166 1200
python3 -B schedule_grid.py --refresh 60 --cap 24 --intervals 24
python3 -B -m unittest -q
```

### For longer captures, use a file or a pipe

Save one absolute timestamp per line in UTF-8, keeping order and repeated
values. Avoid headers, blank lines, and relative durations. Do not split a
capture into separate commands; a conflict can cross the split.

```sh
python3 -B trace.py --sensitivity --min-gap-ms 100/3 --input timestamps.txt
python3 -B trace.py --error-ms .5 --min-gap-ms 100/3 --count-short 2 --input - < timestamps.txt
```

`--input -` reads standard input. Choose either file/stdin or positional
timestamps. The tool reads the whole capture before classifying it.

### Inspect stored video frame timestamps

With FFmpeg's `ffprobe` installed, extract exact rational milliseconds from
the first video stream of a local video:

```sh
python3 ffprobe_timestamps.py clip.mp4 > timestamps.txt
python3 trace.py --error-ms 0 --min-gap-ms 1001/30 --input timestamps.txt
```

This checks the stored PTS against a 30000/1001 fps spacing rule (only use
that rule if it is actually intended). It uses the integer frame PTS and
stream time base rather than rounded decimal display values. Use
`--video-stream 1` for the second video stream. Missing or decreasing
PTS are rejected. It does not measure display timing or infer an error
bound for an earlier source clock. [Reproduce the rounding demonstration](FFPROBE-CASE.md).

For editorial handoff with a declared continuous interval, [locate the
exact frame and identify the source bytes](FRAME-LOCATION-RECEIPT.md).

## When the clock error is unknown

Use `--sensitivity` instead of `--error-ms` to see exactly where the
verdict changes as the common error bound grows:

```sh
python3 -B trace.py --sensitivity --min-gap-ms 100/3 1000 1033 1066 1099 1132 1166 1200
```

This prints `consistent_from_ms: "0"` and
`compliant_possible_from_ms: "2/3"`. An independently justified bound
smaller than 2/3 ms proves a short gap for this trace; exactly at 2/3 ms,
a compliant reconstruction already fits because the intervals are closed.
`required_span` identifies the zero-based endpoint pair setting that threshold.

Below `consistent_from_ms` the samples cannot even describe a nondecreasing
trace; do not label that range as a cadence violation. At or above
`compliant_possible_from_ms`, `compliant_guarantee` says whether all
reconstructions are compliant: `bounded` includes its endpoint, `none`
means a short-gap reconstruction is always possible in that range, and
`all_consistent` covers a zero minimum or fewer than two callbacks.
The command does **not** estimate actual measurement error from the trace.

## How often must the short gap occur?

A violation only says that at least one interval was too short. To find the
fewest short gaps compatible with the entire trace, set a search budget:

```sh
python3 -B trace.py --error-ms .5 --min-gap-ms 100/3 --count-short 2 1000 1033 1066 1099 1132 1166 1200 1233 1266 1299 1332 1366 1400
```

This reports `status: "exact"` and `minimum_short_gaps: 2`. It returns a
nondecreasing `witness` attaining that number and the zero-based start indices
of its short gaps. Those indices describe the witness, not gaps that must
individually be short. Lowering the budget to 1 returns
`{"lower_bound": 2, "status": "over_budget"}` rather than an exact count.
A contradictory timestamp order returns `inconsistent`, not a count.

The count search keeps the earliest feasible timestamp for each budget at
each sample. Keeping an earlier timestamp cannot make the next gap harder
to satisfy. The cost is proportional to samples × (budget + 1), so start
with a small budget for a long trace. This synthetic example
appends the clustered block to itself. Appending the spread block instead
keeps the same mean, duration, histogram and error threshold, but reduces the
unavoidable short-gap count from two to one.

## How often must a gap exceed an upper bound?

Use `--max-gap-ms` when you want a hard deadline between consecutive
callbacks, not when setting a maximum average FPS. The command computes the
exact fewest gaps strictly **greater** than your bound, with no search budget.
It returns both a feasible reconstruction and edge-disjoint spans that each
require at least one long gap.

```sh
python3 -B trace.py --error-ms .5 --max-gap-ms 100/3 1000 1034 1068 1101 1134 1167 1200 1234 1267 1301 1334 1367 1400
python3 -B trace.py --error-ms .5 --max-gap-ms 100/3 1000 1034 1068 1101 1134 1167 1200 1234 1268 1301 1334 1367 1400
```

Only one timestamp differs, by 1 ms. Both synthetic traces average 30 Hz, have
four printed gaps of 34 ms and eight of 33 ms, and pass every upper-gap check
in isolation. The exact minimum is nevertheless **one vs. two**. In the
second trace, spans [0,2] and [6,8] each have at least 67 ms of elapsed time,
but two compliant gaps allow at most 66⅔ ms. The spans share no edges; the
returned witness attains their count. Witness gap indices can change with
another reconstruction. Zero means a compliant reconstruction is possible,
not that all compatible reconstructions are compliant.

To see why the scan works, maintain the reachable prefix minimum (the
largest lower bound so far) and maximum (the lesser of the current upper
bound and the last maximum plus the threshold). If the prefix minimum cannot
be reached, spend one long gap and restart the maximum at this sample's
upper bound. The earlier upper bound that supplies the limiting maximum
and the current lower bound certify a mandatory long gap between them.
The restart makes successive certificates edge-disjoint. Backtrack with
the saved maxima to produce a feasible sequence. Contradictory interval
order is reported separately. See [proof and synthetic replay](UPPER-GAP.md).

## When both a minimum and maximum are required

The [two-sided solver and proof](BAND.md) shows that the independently
minimal short and long counts can be attained **in the same trace** under
the independent-window model. It constructs that trace rather than just
adding separate statistics.

```sh
python3 -B band.py --error-ms .5 --min-gap-ms 2 --max-gap-ms 3 .5 .5 9.5 12.5
```

## What this answers

* **Inconsistent:** no nondecreasing actual trace fits the supplied bounds.
* **Violation:** ordering is possible, but every valid reconstruction has
  a gap shorter than requested. The certificate gives the earliest-tied
  shortest conflicting sample span (zero-based indices).
* **Ambiguous:** one compliant reconstruction and one violating reconstruction
  both fit. The tool returns both as independently checkable exact fractions.
* **Compliant:** every valid reconstruction meets the minimum. Zero or one
  callbacks have no gaps and are vacuously compliant, not evidence of good cadence.

For interval `[L_i,U_i]` and required spacing `T`, the earliest possible
compliant time is the larger of `L_i` and `E_(i-1)+T`. If it exceeds `U_i`,
some `L_j + (i-j)T > U_i` explains the failure. A monotone deque finds the
shortest certificate in linear scans with exact rational arithmetic.
This is a one-dimensional specialization of [temporal constraint
networks](https://doi.org/10.1016/0004-3702(91)90006-6), not a new general
reasoning algorithm.

On a *simulated* exactly periodic 60 Hz scheduler, strictly waiting at least
1/24 s forces at least three refresh intervals between callbacks (20 Hz).
Alternating two and three refresh intervals gets the desired 24 Hz on average
but necessarily has some gaps shorter than 1/24 s. This is an independent
model to help identify which promise a cap is actually meant to make.

## A recorded Chrome DevTools example

On [one public Chrome DevTools trace](DEVTOOLS-CASE.md), 45 adjacent pairs
individually prove a gap above 50.05 ms after rounding, while the full sequence
proves at least 47. The same rounded trace admits every count from 47 through
60 under the exact integer half-up rule. This is a measurement of callback
markers, not display presentation or device frame loss.

## Use and limits

Record timestamps at callback entry (not frame IDs or rAF-supplied planned
time), preserve source order, and state a justified error envelope and clock
domain. The CLI uses a common absolute error; the Python API accepts per-sample
bounds. The model is nondecreasing, single-clock, and allows any timestamp
assignment inside independent closed error boxes; correlated bounds or
different quantizer tie rules can strengthen the conclusion, not be
silently assumed. Browser high-resolution timers may apply implementation
dependent [coarsening](https://www.w3.org/TR/hr-time-3/#dfn-coarsen-time).
Printed precision does not establish actual error.

This tool checks callback spacing, not missing frames, display presentation,
GPU latency, or whether a product intended any hard spacing promise.
[PixiJS #12440](https://github.com/pixijs/pixijs/issues/12440) is a practical
example of maintainers measuring irregular callback spacing. That report
focuses on long gaps; the project does not claim to diagnose that failure
from the short-gap result, and neither of the two table traces comes from PixiJS.

## Replaying production ticker code with a synthetic clock

We also ran the pinned [PixiJS v8.23.0 Ticker](https://github.com/pixijs/pixijs/blob/1e707686d00a2a8cd6432b047e56034fc7e7a909/src/ticker/Ticker.ts)
with 3,600 explicitly supplied ideal 60 Hz updates. The harness checks the
three upstream source hashes and resolves extensionless imports; it does not
rewrite or bundle the upstream implementation. Run with Node 24.24.0,
Python 3, and an existing upstream checkout:

```sh
git clone --depth 1 --branch v8.23.0 https://github.com/pixijs/pixijs.git /tmp/pixi-8.23.0
for cap in 30 24; do
  node --experimental-transform-types replay-pixi.mjs /tmp/pixi-8.23.0 "$cap" --trace |
    python3 -B analyze_pixi.py | diff -u "pixi-v8.23.0-$cap.json" -
done
```

At the 30 Hz cap, **1,789 callbacks** reproduce the issue reporter's
count, with **23 three-refresh waits**. None of the ideal-grid gaps is below
1/30 s, though **1,177** rounded printed gaps look short (33 ms).
The rounded trace is ambiguous, correctly avoiding a false accusation.
At the 24 Hz setting, **670 two-refresh gaps** are strictly too short
*if* the desired contract is a hard 1/24 s minimum. The shortest
certificate covers one gap: even allowing rounding, 34 ms cannot reach
41⅔ ms. This is an external implementation replay on a synthetic
schedule, not a browser timing measurement or a claim about the API's
promise at either cap. It shows why late/missing callbacks and early
callbacks must be reported separately.

### Same counts are not the same replay

The baseline feeds `1000 + i * (1000 / 60)` to the ticker, evaluating
`1000 / 60` first. A negative control feeds `(60 + i) * 1000 / 60`.
The expressions are algebraically equal, but JavaScript evaluates their
intermediate operations with floating-point rounding.

```sh
node --experimental-transform-types replay-pixi.mjs /tmp/pixi-8.23.0 30 --trace --alternate-grid |
  python3 -B analyze_pixi.py | diff -u pixi-v8.23.0-30-alternate-grid.json -
```

Both 30 Hz runs give 1,789 callbacks, the same frame-gap and rounded-ms
histograms, and the same verdicts. Yet **97 of 1,789 callback positions
in the ordered reports give different frame indices**. Each run has 23
three-refresh gaps, and none starts on the same frame in both runs.
The `grid_formula` field records the actual timestamp expression, and
the `ordered_trace_sha256` fields differ. This is evidence that totals
cannot establish replay equivalence, not that either grid is a better
model of a browser.

The digest is SHA-256 over the ASCII line `cadencewitness-trace-v1`
followed by one line per callback: `frame_index,rounded_ms` in decimal
with no spaces. Every line, including the last one, ends with LF. The
replay prints the digest even without `--trace`; with `--trace`, the
Python analyzer recomputes it and rejects a mismatch. It fingerprints
the ordered callback observations, not the full input clock or a
browser run.

### Changing only the clock origin can change late-wait counts

The harness can translate the synthetic clock and both initial ticker time
fields together, preserving the modeled starting phase. It compares the
unchanged pinned Ticker class with a separate exact 1/3 ms recurrence that
keeps the integer truncation and remainder rule:

```sh
node --experimental-transform-types replay-pixi.mjs /tmp/pixi-8.23.0 30 --origin-study |
  diff -u pixi-v8.23.0-origin-study.json -
```

At 30 Hz, the production Number path gives 23, 19 and 29 three-refresh
waits at origins of 1,000 ms, 16,384 ms and 1,000,000 ms. The exact
recurrence gives all 1,800 callbacks and zero three-refresh waits at
each origin. At 24 Hz, both paths yield 1,424 callbacks and the same
interval histogram at the tested origins: 670 two-refresh and 753
three-refresh waits, which are the expected tradeoff for that comparison,
not a count of dropped displayed frames.

This isolates finite-precision arithmetic in this **ideal-grid replay**.
The control is not a proposed patch, real device measurement, or evidence
that the actual initial time fields should be changed in an application.

## Frame counts can disagree with the actual clip

[Twenty stored samples, only nineteen decoded frames](TRIM-DELIVERY.md)
replays three real FFmpeg MP4 trims with identical container sample counts
but different default decoded frame counts and reported durations. It
also rejects swapped clips with the same counts, duration, and PTS.

## Video content witness: identical timestamps do not imply motion

The timestamp audit cannot detect visually repeated content when presentation
timestamps remain regular. For a local video, optionally run:

```sh
python frame_repeats.py video.mkv
```

This uses FFmpeg's existing [framehash](https://ffmpeg.org/ffmpeg-formats.html#framehash)
muxer with SHA-256 and passthrough timestamps. The companion ffprobe extraction
checks that the hash records and source frame PTS agree exactly, including
the time bases; otherwise it refuses to report repeated-frame runs.
It reports adjacent identical decoded hashes, frame indices (zero-based),
and the span between their first and last PTS, not a freeze duration.
A static shot or intentional hold is not a dropped frame, and compression or
subtle motion can change hashes. For perceptual near-freezes, FFmpeg already
provides [freezedetect](https://www.ffmpeg.org/ffmpeg-filters.html#freezedetect).
Neither measure establishes actual display behavior or creative quality.

Reproduced with FFmpeg 7.1.6, using generated, lossless FFV1 test video:

```sh
ffmpeg -f lavfi -i 'testsrc2=size=160x90:rate=30:duration=3' -c:v ffv1 motion.mkv
ffmpeg -f lavfi -i 'testsrc2=size=160x90:rate=30:duration=2' -vf 'tpad=stop_mode=clone:stop_duration=1' -c:v ffv1 hold.mkv
python frame_repeats.py motion.mkv
python frame_repeats.py hold.mkv
```

Both 90-frame files have **identical** exact PTS lists. The moving control has
no adjacent equal hashes; the held clip has 30 equal adjacent pairs, one run
of 31 frames (indices 59–89, PTS span 1,000 ms). A third variable-rate selection
fixture has 28 frames and no adjacent equal hashes; its exact grid reconciles
too. The wrapper is read-only, maps one video stream, and doesn't add audio.
This is a narrow evidence adapter for the existing timing audit, not a new
general-purpose freeze-detection algorithm.

## Stream-copy concat preflight: 120 correct frames on the wrong timeline

FFmpeg's [concat demuxer](https://ffmpeg.org/ffmpeg-formats.html#concat)
requires compatible streams, including matching time bases. Equal FPS,
resolution, codec, frame count, and even decoded content are not sufficient
to establish matching playback timing.

For **single-stream video-only** local files, check five basic properties
before concatenating with stream copy:

```sh
python concat_preflight.py first.mp4 second.mp4 third.mp4
```

Exit 0 means the checked fields match (not that all concatenation
requirements have been satisfied); 1 means a mismatch; 2 means the check
could not be completed. Inputs with multiple streams are unsupported.
This is a conservative helper, not an automatic repair or a full check of
codec parameters, edit lists, packet boundaries, durations, or audio.

On FFmpeg 7.1.6, I tested two generated, silent, 2-second H.264 videos
(160x90, yuv420p, 30 fps, 60 frames each; no B-frames), with MP4 video
track timescales of 90,000 and 30,000:

```sh
ffmpeg -f lavfi -i 'testsrc2=size=160x90:rate=30:duration=2' -c:v libx264 -pix_fmt yuv420p -bf 0 -g 30 -video_track_timescale 90000 a.mp4
ffmpeg -f lavfi -i 'testsrc2=size=160x90:rate=30:duration=2' -vf hflip -c:v libx264 -pix_fmt yuv420p -bf 0 -g 30 -video_track_timescale 30000 b.mp4
python concat_preflight.py a.mp4 b.mp4
```

Concatenating with `-f concat -c copy` exited 0 but warned about
non-monotonic DTS. The output contained all 120 decoded frames, in the
expected exact SHA-256 content sequence, yet lasted only **1.978444 s**
instead of 4 s. Exact PTS intervals were 59 gaps of 100/3 ms and 60
gaps of 1/90 ms.

For these compatible synthetic codecs and parameters, remuxing the
second input with `-c copy -video_track_timescale 90000` before
concatenating preserved the decoded content and restored all 119
intervals to 100/3 ms and duration to 4 s. This is a known concat
precondition, not a defect in FFmpeg, and remuxing is not a universal
repair when other stream properties differ. After concat, still validate
the output's timeline and content against the intended sequence.

The reproducible test uses the actual FFmpeg and ffprobe binaries:

```sh
python -m unittest test_concat_preflight -v
```

## Timeline receipt: every expected image can survive at the wrong time

The preceding preflight checks stream properties, not edit timing. A
second controlled experiment used the **same three silent clips** and
same stream-copy settings in both assemblies. Only the first two concat
duration directives changed. On FFmpeg 7.1.6:

| Evidence | Approved control | Shifted assembly |
| --- | --- | --- |
| Five preflight stream fields | agree | agree |
| Decoded frame count | 180 | 180 |
| Ordered decoded SHA-256 hashes | identical | identical |
| First / last PTS (90 kHz) | 0 / 537000 | 0 / 537000 |
| Stream and container duration | 6 s | 6 s |
| First and second seam gap | 33⅓ / 33⅓ ms | 50 / 16⅔ ms |
| Frames at different PTS | 0 | 60 |

All 60 frames of the middle shot moved 1,500 ticks (exactly 50/3 ms)
later. Both concat runs exited 0 without warnings. The other 177 gaps
remain 3,000 ticks. This is a synthetic negative control using the
[documented duration directive](https://ffmpeg.org/ffmpeg-formats.html#concat),
not an FFmpeg defect or a claim that any intentional retiming is wrong.

Reproduce in a new temporary directory with FFmpeg/libx264:

```sh
for i in 1 2 3; do
  ffmpeg -v error -f lavfi -i testsrc2=size=160x90:rate=30:duration=2 \
    -vf "hue=h=$((i*80))" -an -c:v libx264 -pix_fmt yuv420p -bf 0 \
    -video_track_timescale 90000 "$i.mp4"
done
printf "ffconcat version 1.0\nfile '1.mp4'\nduration 2.000000\nfile '2.mp4'\nduration 2.000000\nfile '3.mp4'\nduration 2.000000\n" > good.ffconcat
printf "ffconcat version 1.0\nfile '1.mp4'\nduration 2.016667\nfile '2.mp4'\nduration 1.983333\nfile '3.mp4'\nduration 2.000000\n" > shifted.ffconcat
for name in good shifted; do
  ffmpeg -v warning -f concat -safe 1 -i "$name.ffconcat" -c copy -an \
    -video_track_timescale 90000 "$name.mp4"
done
python /path/to/cadencewitness/timeline_receipt.py good.mp4 shifted.mp4
```

The new read-only command compares two **local** videos against an
independently approved reference. It requires exact ordered decoded
frame hashes/byte sizes and rational PTS, returning 0 for both identical,
1 for differences, and 2 for an inability to compare. When the
decoded sequence is identical, it groups contiguous frame indices
sharing a nonzero PTS offset (positive means the candidate is later).
It does not estimate correspondence after content changes, align
different edits, compare audio, inspect frame durations, judge quality,
or auto-fix the result. Lossy re-encoding may change decoded hashes even
when the images look similar. An intended hold or shift should be
reviewed, not labeled a dropped frame.

### Same decoded frames and PTS can still mean a different duration

The default timeline receipt intentionally compares frame starts and
content, not the duration of the selected stream. Where the delivery
contract also requires equal reported video stream duration, use:

```sh
python timeline_receipt.py --require-stream-duration approved.mp4 candidate.mp4
```

The added fields use exact `duration_ts * time_base * 1000` rather than
rounded decimal seconds. A mismatch makes the receipt exit 1 even if the
PTS and decoded hash sequences agree. Missing or invalid positive
`duration_ts` makes this opt-in check unavailable (exit 2); it is not
silently replaced by the overall container duration or an average FPS.
This compares the video stream's reported duration, not actual user-agent
playback, audio length, the duration of every individual frame, or the
semantics of arbitrary edit lists.

On FFmpeg 7.1.6, a controlled silent MP4 remux changed only the final
packet's duration from 1,000 to 16,000 ticks at a 30 kHz time base.
The 60 decoded frame hashes and all frame PTS were identical to the
reference, but the reported stream duration increased from 2,000 ms to
2,500 ms. The default receipt matched, while the opt-in duration receipt
rejected the changed duration. This is a deliberate metadata change,
not an FFmpeg bug, dropped-frame claim or quality judgment. The test
suite includes a smaller reproduction using the built-in MPEG-4 encoder.

### Compare reported pixel geometry too

A delivery may preserve exact decoded sample bytes, frame PTS and reported
stream duration yet change the display-aspect metadata. The opt-in mode

```sh
python timeline_receipt.py --require-stream-duration --require-reported-geometry approved.mp4 candidate.mp4
```

also compares the selected video stream's width, height and positive
sample aspect ratio (SAR) as exact rationals. It reports the derived
width × SAR / height ratio before rotation. Missing/invalid geometry
makes the requested check unavailable (exit 2). Either optional check
can be selected independently; the default frame/PTS comparison is unchanged.

Actual FFmpeg 7.1.6 controlled silent MPEG-4 MP4 experiment: a
160 × 90, 30-frame, one-second reference had SAR 1:1 and display ratio
16:9. A stream-copy remux with `-aspect 4:3` changed reported SAR to 3:4
and display ratio to 4:3, with all decoded frame hashes, PTS and reported
duration unchanged. FFmpeg warned that overriding aspect ratio with
stream copy may produce invalid files; this was a negative control,
not a recommended encoding workflow. The previous receipt matched,
while the optional geometry receipt rejects the changed metadata.

This is a comparison of the **reported stream fields**, not a rendering
test and not a complete display-shape audit. It does not account for
rotation matrices, crop/clean-aperture metadata, variable per-frame
geometry, player scaling, color metadata or visual quality.

A stronger [H.264 aspect-layer receipt](H264-ASPECT-LAYER-RECEIPT.md)
checks the MP4 sample entry's explicit pixel-aspect ratio against the
SAR independently reported for a copied elementary H.264 stream. The
same reported 16:9 MP4 geometry and decoded pixels can come from a
conflicting container-only override or matching coding declarations.

A separate [chapter delivery receipt](CHAPTER-RECEIPT.md) checks exact chapter
boundaries and titles. Native stream-copy controls retain the video packet
hash and decoded pixels even when the entire chapter inventory disappears.
It is a navigation metadata check, not a video quality score.

The [decoded RGB reference receipt](DECODED-RGB-RECEIPT.md) checks actual converted bytes under an explicit channel tolerance, separately from native sample identity.

An independent [color metadata receipt](COLOR-METADATA-RECEIPT.md)
compares explicitly selected color declarations. A synthetic stream-copy
replay shows identical packet data, native YUV samples and timestamps
can still yield different RGB conversion samples. It is not a color
grading or display fidelity audit.

### Explain a difference caused by declared orientation

[MoviePy orientation replay](MOVIEPY-ROTATION-REPLAY.md): distinguish the reported scalar rotation from actual decoded frame shape and RGB bytes.

```sh
python timeline_receipt.py approved.mp4 delivered.mp4 --require-display-matrix
```

This opt-in comparison adds exact reported stream Display Matrix coefficients
and an independent FFmpeg decode with automatic rotation disabled. The normal
frame comparison still includes FFmpeg's default autorotation. A synthetic
96 × 64, four-frame silent MP4 stream-copied with 90° and 180° declarations
has identical no-autorotate frame hashes and PTS; normal decoded hashes and
declared matrices differ. The original geometry check alone reports the same
coded dimensions and sample aspect ratio. Matching declarations are required
in this mode; two absent matrices compare as equally absent, not as a proven
identity transform. Exact coefficient comparison is conservative and may
flag equivalent representations. This is not an audit of player behavior,
all rotation metadata, per-frame transforms, or subjective picture quality.

The stronger [same-angle native regression](test_display_matrix.py) shows why
the full matrix matters. With FFmpeg 7.1.6, stream-copy with a 180° rotation
and the same rotation plus a vertical reflection both report −180°, 96 × 64,
and identical four encoded packet hashes, stored frames and PTS. The first
two diagonal matrix coefficients are (−65536, −65536) versus
(−65536, +65536); default autorotation produces different frame bytes. Manual
software hflip + vflip and hflip respectively reproduce those exact decoded
bytes, while an independently remuxed same-matrix control passes. The
existing receipt flags the second delivery with the explicit matrix mode.
This synthetic silent fixture is a renderer-specific control, not a claim
about all players or missing matrix metadata.

### Select the intended video track independently in each file

The receipt normally checks video ordinal 0, not whichever track a player
may choose. For an explicitly approved pair of tracks, use zero-based
video-stream ordinals (not absolute container stream indices):

```sh
python timeline_receipt.py approved.mp4 delivered.mp4 --reference-video-stream 1 --video-stream 0 --require-stream-duration --require-reported-geometry --require-display-matrix
```

All requested checks use the same selected ordinals, which appear in the
JSON report. Missing or negative ordinals are refused (exit 2). No
automatic stream matching, default-track selection, or all-stream
acceptance is inferred.

Actual FFmpeg 7.1.6 silent synthetic MP4 replay: both files have a
four-frame blue first track and a separate eight-frame default track.
Only the latter track changes from red to green. The ordinary first-track
receipt matches; selecting ordinal 1 on each side rejects the changed
frames despite equal PTS, two-second reported duration and geometry.
Reordering the unchanged reference tracks and selecting 1 → 0 matches
with all three optional checks. The default disposition was independently
probed; this does not establish player selection behavior. The fixture
uses generated colors, no commercial media, and leaves files unchanged.

### Compare subtitle delivery independently

[Plain subtitle overlap projection](SUBTITLE-OVERLAP-RECEIPT.md) preserves approved simultaneous line occupancy across a single-track mov_text conversion, checked after decoding.

The [SubRip subtitle receipt](SUBTITLE-RECEIPT.md) checks ordered
packet payloads and exact cue timing. On a real synthetic silent
video, delaying only the middle subtitle by 200 ms left the video
receipt unchanged but failed the subtitle check. Use it alongside
the independent video receipt, not as a subtitle rendering or
speech-alignment assessment.

The [explicit Chinese subtitle script replay](SUBTITLE-SCRIPT-REPLAY.md)
uses native MKVToolNix to inspect and bind Matroska BCP 47 declarations
to extracted packet identities. Legacy ffprobe `chi` labels can agree
even when named scripts are reversed; legacy-only is unverified for
the script-specific contract. No new core dependency.


### Audio track roles and default selection

The [audio role replay](AUDIO-ROLE-REPLAY.md) shows how a lossless
two-track remux can preserve both exact decoded signals while changing
the default flag and FFmpeg's automatic audio selection. Reordering
with the correct roles is a positive control; incorrect language tags
and ambiguous duplicate contents are separate outcomes.

### Compare styled ASS subtitle initialization

The [ASS header receipt](ASS-HEADER-RECEIPT.md) checks declared codec
initialization bytes separately from ordered dialogue packets and timing.
One real libass rendering control changed only a style alignment: all
packet bytes and timestamps still matched, but ten rendered frames differed.
Matching declarations are not a font or player rendering guarantee.

### AAC packet receipt: matching payloads do not establish the same origin

For one selected AAC stream in each trusted local file, compare ordered
packet SHA-256s separately from codec initialization and audio shape,
exact rational PTS/DTS/durations, and the reported per-packet sample
skip/discard values:

```sh
python aac_receipt.py original.m4a delivered.m4a
```

Optional audio-stream ordinals are zero-based (`--reference-audio-stream`
and `--audio-stream`). Exit 0 means these specific observations match;
1 means an observed difference; 2 means the review is unavailable.
The report returns packet indices, not audio or packet contents.
Missing trim metadata is distinguished from an explicit zero;
other side data is outside this receipt. It is read-only and does
not claim equal decoded PCM, player synchronization, or complete
container equivalence.

A [companion actual FFmpeg replay](https://github.com/aevumworks/onsetwitness/blob/955999c6e9992e5966b904a4461d21a20418fac5/replay_aac_priming.py)
encodes a synthetic impulse once, stream-copies M4A to ADTS and back,
and independently decodes the files. In FFmpeg 7.1.6, the two M4A
files preserve all nine ordered packet payloads. The receipt matches
the source against itself, but distinguishes the round-trip file:
initialization hash differs, all nine packet times differ, and
packet zero loses its 1024-sample skip declaration.
The companion experiment finds an actual 21.33 ms decoded origin
difference at 48 kHz; it is not a universal AAC correction value.
The optional integration test uses that same isolated synthetic
scenario and the actual command entry point.

### Check numbered source frames before encoding

[Frame-sequence inventory receipt](FRAME-SEQUENCE-RECEIPT.md) checks
the explicit expected index range before encoding. Actual FFmpeg
encoded only two of six intended frames after an internal gap and
five after a leading gap, returning exit 0 both times. The read-only
check flags missing indices without interpreting image contents.

### Check transparency before using a VP9 overlay

[ProRes 4444 alpha receipt](PRORES-ALPHA-RECEIPT.md) verifies actual decoded alpha across all frame ordinals, not just a profile label.

[VP9 alpha review](VP9-ALPHA-REVIEW.md) compares first-frame alpha
observations from native and libvpx decoders. In a controlled actual
WebM fixture with the same container declarations, 192 of 256 alpha
pixels differ; a fully opaque control agrees. This documents known
decoder capability differences rather than a discovered codec defect.

### Broadcast Wave placement can change while PCM is identical

[Declared BWF origin receipt](BWF-ORIGIN-RECEIPT.md): real FFmpeg
stream-copy retains the same raw PCM but can emit an altered or
missing bext time reference. The local `bwf_origin_review.py` checks
both the 64-bit sample reference and the independent PCM contract;
missing is unknown, not zero. No audio or DAW placement is inferred.

### Embedded attachment integrity

[Matroska attachment receipt](ATTACHMENT-RECEIPT.md): verify named embedded
resources using size, MIME and exact payload hashes, independently of decoded
video equality. Run the native stream-copy regression with FFmpeg/FFprobe.

- [Source timecode receipt](TIMECODE-RECEIPT.md): native MOV stream-copy controls preserve video packet/decoded hashes and timestamps while timecode changes or disappears.

### Equal decoded frames can still carry different interlaced-field instructions

The [field-order receipt](field_order_receipt.py) compares the first video
stream's reported field-order declaration and the sequence of decoded frame
flags. It is distinct from frame pixels, average frame rate, or timestamp
acceptance. Unknown declarations or missing frame flags are unavailable,
not a match.

```sh
python field_order_receipt.py reference.mkv delivered.mkv
python -m unittest test_field_order_receipt -v
```

The native FFmpeg/ffprobe 7.1.6 replay generates eight 64×48 test-pattern
frames at 8 fps, applies `setfield=prog/tff/bff`, and writes lossless
FFV1 MKV. All three files' ordinary decoded YUV420p sequences have the
same bytes and SHA-256. Applying the explicit filter
`yadif=mode=send_field:parity=auto:deint=interlaced` with passthrough output
timing yields:

| Authored field flag | ffprobe stream order | Per-frame decoded flags | Ordinary frames | Explicit filter frames |
| --- | --- | --- | ---: | ---: |
| Progressive | progressive | progressive × 8 | 8 | 8 |
| Top field first | tb | top first × 8 | 8 | 16 |
| Bottom field first | bt | bottom first × 8 | 8 | 16 |

The two explicitly filtered interlaced results also have different
decoded byte digests. These are synthetic flag-only controls, not
captured interlaced motion, automatic player behavior, or evidence that
deinterlacing should be enabled for any particular video.

The CLI exits 0 for matching declarations and complete flag order,
1 for a known difference, and 2 when evidence cannot be obtained.
It reports first differing overlapping frame index and differing
flag counts without writing media. Frame flags are compared in ffprobe
decoded order, not bound to independent PTS or content identity; those
require separate frame/timeline receipts. The source-local pilot is
restricted to a trusted local first video stream, capped at 100,000
returned frames and a 60-second probe timeout. It is not a hard memory
limit, track-selection audit, interlace detector or quality assessment.

### Identical GIF frames do not establish identical looping behavior

Loop declaration is a separate delivery contract from the decoded
frame sequence and per-frame duration. A native FFmpeg 7.1.6 GIF replay
encoded the same invented 32×24 test pattern at 2 fps, producing three
500 ms images. Pillow 13.0.0 verified identical RGBA bytes and durations
for each corresponding frame across all four actual outputs:

| FFmpeg muxer option | Pillow reported loop | Image count | Frame comparison |
| --- | --- | ---: | --- |
| `-loop -1` | absent | 3 | exact |
| `-loop 0` | 0 | 3 | exact |
| `-loop 1` | 1 | 3 | exact |
| `-loop 2` | 2 | 3 | exact |

Two malformed controls insert an additional contradictory loop count 2
before or after the original zero extension. Pillow 13.0.0 still reports
three frames but chooses loop 0 or 2 respectively in the two orders.
The strict declaration receipt refuses both rather than using first- or
last-value selection.

Here 0 is the explicitly declared infinite-loop convention of the
FFmpeg muxer; the other integer values are the raw Netscape loop
extension counts. Absence is not an explicit zero. No viewer playback
or repeat-count interpretation across players was measured.

```sh
python gif_loop_receipt.py delivery.gif --expected-loop 0
python gif_loop_receipt.py delivery.gif --expected-loop absent
python -m unittest test_gif_loop_receipt -v
```

The read-only structural checker reports a single explicit
NETSCAPE2.0 loop count or its absence and the number of image
descriptors. It walks bounded GIF blocks and subblocks rather than
searching compressed data for a marker. It refuses duplicate or late
loop declarations, the alternate ANIMEXTS1.0 loop extension, incomplete
blocks and trailing data. Exit 0 matches the requested raw declaration,
1 differs, and 2 means unsupported or unavailable. Up to 64 MiB and
one million blocks; it does not decode frame pixels, validate LZW or
all GIF grammar, interpret other applications' extensions, certify
timing or guarantee browser/player iteration. Pair with a real frame
and viewer check where playback behavior matters.

### APNG default image and actual played frames are independent

A PNG fallback image can also be frame 1 of an APNG animation, or it
can be a separate static image that is never played. The [PNG Third
Edition animation specification](https://www.w3.org/TR/png-3/#4Concepts)
and [Pillow APNG documentation](https://pillow.readthedocs.io/en/stable/handbook/image-file-formats.html#apng-sequences)
distinguish these cases.

Three original 4×4 solid-color APNGs written by Pillow 13.0.0 had
three *indexed images* in all cases. Actual FFmpeg 7.1.6 single-play
decoding with `-ignore_loop 1 -fps_mode passthrough` and RGB24 raw
output emitted the following exact pixel sequences:

| Fixture | Static fallback | Indexed images | Actual decoded played frames |
| --- | --- | ---: | --- |
| A, included default | red | 3 | red, green, blue |
| B, separate default | red | 3 | green, blue |
| C, separate default | yellow | 3 | green, blue |

A/B match the static preview but not playback; B/C match playback
but not the preview. Compare the intended contract explicitly:

```sh
python -m pip install Pillow==13.0.0
python apng_playback_receipt.py approved.png delivered.png --scope playback
python apng_playback_receipt.py approved.png delivered.png --scope both
python -m unittest test_apng_playback_receipt -v
```

Use `--scope preview` for static fallback equality; `playback` for
ordered Pillow-decoded RGBA canvas digests, exact declared delays and
play count; `both` for both (not exact byte identity). Exit 0 matches,
1 differs, 2 unavailable. The bounded control-chunk walk crosschecks
the actual Pillow indexing and animation control count and sequence;
CRC or incomplete control records fail. It accepts only trusted
local noninterlaced 8-bit RGB/RGBA APNGs up to 32 MiB, a 1024×1024
canvas, at most 256 played frames and a 32-million-pixel decode budget.
No source modification, no color-management equivalence, no general PNG
validator, no proof of browser playback, timing implementation or
visual equivalence in other readers.

### WebVTT text and timestamps can match while cue settings are lost

A subtitle conversion can preserve every decoded text packet and exact
start/duration but lose cue IDs and placement settings. These are
separate packet side-data observations in native FFprobe. Compare
standalone WebVTT tracks explicitly:

```sh
python webvtt_settings_receipt.py reference.vtt delivered.vtt
python -m unittest test_webvtt_settings_receipt -v
```

The receipt requires a reference with observed cue settings. It compares
exact packet timing, payload sequence, optional observed WebVTT ID
digests and observed WebVTT Settings digests independently. The output
reports equality and changed cue indices when the text and timing
sequences align, not cue text, IDs, or settings themselves. Exit 0
matches all four, 1 differs, 2 cannot review. Missing digest support or
ambiguous side-data entries fail unavailable.

Actual FFmpeg/FFprobe 7.1.6 on two invented cues with explicit IDs and
line/position/align/size settings:

| Delivery path | Exact timing and payload | Cue ID differences | Cue settings differences | Receipt |
| --- | --- | --- | --- | --- |
| Native WebVTT stream copy | Same | None | None | Match |
| Changed first cue line/position settings only | Same | None | Cue 0 | Mismatch |
| Native WebVTT → SRT → WebVTT | Same | Cues 0,1 | Cues 0,1 | Mismatch |

The last path loses IDs and placement side data even though the packet
hashes and millisecond timing remain identical. This is an observed
format-conversion boundary; it does not imply a bug in FFmpeg.
The test checks that the source bytes remain unchanged. Scope trusted
local standalone WebVTT files ≤16 MiB and 1–10,000 packets using native
FFprobe's observed side-data hashes. Not a complete WebVTT parser,
region/style/CSS audit, semantic equivalent-settings normalization,
browser rendering test, or subtitle accessibility certification.

### WebVTT stream copy can discard STYLE and REGION blocks

Even the cue-settings receipt above can match a native stream copy
that removes the global declarations referenced by unchanged cues.

```sh
python -B webvtt_header_receipt.py approved.vtt delivered.vtt
python -B -m unittest test_webvtt_header_receipt -v
```

Actual FFmpeg 7.1.6, two invented cues, one STYLE and one REGION block:
the ordinary cue receipt matches the original, a stream copy, a
color-only mutation, and a region-width-only mutation. The new gate
accepts only the original. Native stream copy delivered zero declaration
blocks; both literal edits delivered two blocks in their original
order but with one changed block. Source bytes
were unchanged. Exit 0 matches, 1 differs, 2 evidence unavailable.

This is a bounded literal check of ordered STYLE/REGION declarations and
observed cue packet evidence, not a CSS parser or rendering validation.
It normalizes only UTF-8 BOM and line endings; comments are not compared.
It expects a trusted standalone UTF-8 VTT, a blank signature separator,
at least one pre-cue declaration and observed approved cue settings.
Unsupported or late blocks are refused. No subtitle text, CSS, hashes,
or region IDs are emitted. The CLI reads bounded snapshots and never
edits its inputs. It does not normalize equivalent CSS or validate region
references, browser behavior, or accessibility.

### Subtitle text and timing can match while installed fonts change the picture

A silent, authored ASS fixture with one bilingual cue (`Ready 建筑测试`)
uses the same text, style, timestamps, and 384×192 black input in three
native FFmpeg/libass renders. Each run uses an isolated Fontconfig
directory and cache, with the explicitly named DejaVu Sans font and
optionally Noto Sans CJK. Source ASS bytes never change.

| Font environment | Unresolved glyph log lines | Rendered RGB24 |
| --- | ---: | --- |
| Latin + CJK fallback | 0 | Reference frame |
| Latin font only | 4 | 3,330 pixels differ |
| Repeat Latin + CJK | 0 | Byte-identical reference |

This was measured with FFmpeg 7.1.6; the two complete independent
replays yielded identical JSON. [Recorded font and frame hashes](observed-subtitle-fonts.json)
and native fallback logs substantiate the result. FFmpeg exited
successfully even in the missing-font case. Zero unresolved glyph
warnings is not proof of correct typography, regional glyph forms,
positioning or reading order; here the native fallback selected
NotoSansCJKjp-Regular. Use the intended fonts and visually approved
reference renders instead of assuming that matching caption packets
establish matching burned-in subtitles.

```sh
python -B subtitle_font_replay.py --latin /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf --cjk /usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc
python -B -m unittest test_subtitle_font_replay -v
```

Requires Linux FFmpeg with libass/Fontconfig and the two explicit
installed font files. Supply suitable paths in your own local
environment; fonts are not bundled. The replay uses a temporary directory
and a single synthetic frame, not arbitrary subtitle rendering, a
font-coverage certification or a production quality assessment.

## Continuous test verification

The [workflow](.github/workflows/test.yml) runs dependency-free
timing and trace controls on Linux and Windows with Python 3.10/3.12.
A separate Linux native job checks the full suite with FFmpeg, ffprobe,
Pillow and the two explicit installed fonts. It requires actual passing
tests for the subtitle font replay, WebVTT side-data receipt and native
APNG/GIF controls; a skipped required check fails the receipt. Optional
version-specific skips are reported separately, not counted as passes.

The [first hosted run](https://github.com/aevumworks/cadencewitness/actions/runs/51984423986)
passed all four core jobs (28 tests each, zero skips) and the Linux native
job (114 tests, one version-qualified skip). FFmpeg 8.0.1 reproduced the
four designated native font/WebVTT/APNG/GIF observations. The local
FFmpeg 7.1.6 run passed all 114 tests, zero skips; see the actual runner
logs for the different tool versions.

```sh
python -B verify_tests.py
python -B verify_tests.py --native
```

The native job reports actual FFmpeg/ffprobe versions. Its test media
are synthetic or the previously documented repository fixtures; the
core job does not require media tools.


## MP4 layout: equal media packets do not identify where movie metadata starts

The native FFmpeg 7.1.6 experiment uses eight silent fictional 64×48
frames and an ordinary MPEG-4 MP4. The second file is a real stream-copy
remux using `-movflags +faststart`. FFprobe reports equal video packet
payload hashes, PTS, DTS, durations and sizes; independently decoded
RGB frames also agree exactly. The complete MP4 hashes remain different.

| Native output | File bytes | Movie metadata offset | First media-data offset | Layout receipt |
| --- | ---: | ---: | ---: | --- |
| Default ordinary MP4 | 3,193 | 2,309 | 36 | 1 (after data) |
| Stream-copy faststart | 3,193 | 28 | 920 | 0 (before data) |
| Fragmented MP4 control | 3,328 | 32 | 988 | 2 (out of scope) |

Reproduce the two ordinary files in a new empty directory with FFmpeg
already installed. The commands refuse existing output paths:

```sh
ffmpeg -n -f lavfi -i testsrc2=size=64x48:rate=4:d=2 -c:v mpeg4 -q:v 4 tail.mp4
ffmpeg -n -i tail.mp4 -c copy -movflags +faststart fast.mp4
```

The top-level box position is a separate delivery property. Before
uploading or serving a trusted ordinary MP4, check a requirement for
the movie box before the first media-data box:

```sh
python -B mp4_layout_receipt.py candidate.mp4
```

The stdlib-only receipt walks bounded top-level box headers with seeks,
without reading media payloads or modifying the file. It reports the
box positions and count of header bytes actually read, supports ordinary
32-bit, extended 64-bit and end-of-file size declarations, and refuses
malformed lengths, ambiguous/missing movie boxes, visible fragmented
top-level markers and unsupported layout. Exit 0 means `moov` precedes
all `mdat`, 1 means it does not, 2 means the review is unavailable.
The limit is 64 GiB and 10,000 top-level boxes. This does **not** validate
internal sample tables, edit lists, codec support, all fragmentation
features, actual network playback/startup latency, or successful upload.
A before-data layout is not sufficient to prove progressive playback.

```sh
python -B -m unittest test_mp4_layout_receipt -v
```

The first test uses invented headers; the required native test runs
actual FFmpeg/FFprobe, checks every packet and all decoded frame bytes,
and tests the three receipt outcomes before and after read-only review.

### Equal GIF image data and delays can still produce different played frames

[GIF playback receipt](gif_playback_receipt.py) compares the complete
Pillow-composited RGBA frame of each position, its reported duration
and the declared loop count. A three-frame authored fixture retains
every compressed image descriptor and byte except one graphic-control
extension disposal field. Both actual Pillow 13.0.0 and FFmpeg 7.1.6
produce the same canonical visible RGBA for all nine decoded frames:

| Second frame disposal | First and second frames | Third frame at prior blue tile |
| --- | --- | --- |
| Preserve (1) | Equal | Blue |
| Restore background (2) | Equal | Transparent |
| Restore prior (3) | Equal | Red |

Both changed variants keep the same three image-data blocks and 100 ms
delays, yet differ in the third displayed frame. FFmpeg and Pillow
can use different ignored RGB values under alpha zero; the comparison
normalizes only those invisible bytes, preserving every opaque pixel.

```sh
python -B gif_playback_receipt.py approved.gif received.gif
python -B -m unittest test_gif_playback_receipt -v
```

Exit 0 means the limited playback receipt matches; 1 means differences;
2 means unavailable evidence. Trusted local GIFs only, at most 16 MiB,
256 frames, a 1024 × 1024 canvas, and 8 million total canvas pixels;
out-of-canvas rectangles and ambiguous loop extensions are refused.
The tool requires Pillow and reports hashes indirectly through comparison,
not image pixels or paths. FFmpeg is required only for the native replay.
This is not a general GIF validator or a promise about all players'
delay clamping, loop scheduling or rendering. The synthetic controls
do not demonstrate a newly discovered decoder defect.

## WebP subframes can be identical while composited playback differs

[Native animated-WebP blend replay](WEBP-BLEND-REPLAY.md) changes a
single frame-header bit in a native lossless Pillow/libwebp fixture.
The encoded tiles, geometry, durations and loop remain identical,
but two pixels become transparent in the replace arm. Opaque
controls agree. This demonstrates another delivery boundary separate
from the raw tile and timing receipt.

The [ImageMagick follow-up](WEBP-BLEND-REPLAY.md#actual-conversion-control-enable-alpha-before-coalescing)
observes 16 actual option/fixture combinations: coalescing the
transparent replace variant without enabling alpha first loses two
transparent pixels; putting `-alpha on` before `-coalesce` restores
exact RGBA agreement with the native Pillow fixture in this tool build.

## Equal decoded frames can still have different reported keyframe spacing

For workflows with an independently approved bound on reported sync-frame
spacing (such as an editing proxy or a specific delivery checklist), an
identical picture and frame timeline do not establish that bound.

Two actual lossless H.264 clips encoded with FFmpeg 7.1.6/libx264 from
its original synthetic test pattern have all 24 decoded YUV frames
byte-identical and every presentation timestamp identical (12 fps,
2 seconds). Only the configured GOP changes.

| Native clip | Frames | Reported keyframes | Longest keyframe interval including final tail |
| --- | ---: | ---: | ---: |
| GOP 1 | 24 | 24 | 250/3 ms |
| GOP 12 | 24 | 2 | 1000 ms |

For a deliberately chosen 250 ms limit, the first clip matches and the
second does not. This is not a codec error, quality score or measured
seek performance. It is a distinct, explicit delivery condition.

```sh
python -B keyframe_gap_receipt.py received.mp4 --duration-ms 2000 --max-gap-ms 250
python -B -m unittest test_keyframe_gap_receipt -v
```

The command uses ffprobe's decoded frame key_frame and exact integer PTS
with the selected stream time base (default video ordinal 0). It requires
a flagged first frame, strictly increasing timestamps and a separately
declared presentation end relative to first PTS. It checks every interval
between reported keyframes and the final tail against the inclusive
approved bound. SHA-256 before/after identifies the ordinary stable source
without editing it. Exit 0 matches, 1 differs, 2 unavailable. Scope:
trusted local video up to 64 MiB, bounded frame inventory; no network,
player-specific seek measurement, physical random-access proof, closed-GOP
validation, keyframe decoding independence or measured quality guarantee.
The approved maximum is a user-specific condition, not a universal
recommended GOP setting.

### Review an approved batch of video clips

A clip can meet the reported spacing bound while being truncated. With
an independently approved expected frame count, the batch receipt catches
that difference too. Prepare a CSV manifest outside the generated
output, listing only the approved clip inventory:

```csv
id,path,duration_ms,max_gap_ms,expected_frames,video_stream
preview-a,shot-a.mp4,2000,250,24,0
preview-b,shot-b.mp4,2000,250,24,0
```

```sh
python -B keyframe_gap_batch.py approved.csv received-videos --require-manifest-sha256 "$APPROVED_MANIFEST_SHA256"
```

The [batch command](keyframe_gap_batch.py) checks exact manifest bytes
before accessing candidate videos, reads at most 32 declared items, and
preserves each item's ID in the matches/differs/unverified lists. Paths
must be distinct ordinary relative paths under the nominated root; linked
or unavailable candidates are unverified. Each item independently checks
reported gap, approved frame count and source hash. Exit 0 requires every
listed item to match, 1 means a difference with no unavailable item,
and 2 means unavailable evidence (which takes priority). Unlisted files
are deliberately outside scope. Manifest is UTF-8 comma CSV with optional
BOM; no media is written or modified, and no inferred duration or frame
count is accepted.

The [native test](test_keyframe_gap_batch.py) creates three original
lossless H.264 files and one missing candidate. The 24-frame dense GOP
passes; the 24-frame sparse GOP fails the gap bound; the 23-frame dense
GOP passes the 250 ms spacing bound but fails the independently approved
24-frame count. The missing item remains visible and a wrong manifest
pin is refused before item checks. Frame count is still not a proof of
correct image identity or timeline; use the frame-sequence/timeline
receipts for that separate condition.

## Detect late HDR mastering / content-light metadata changes

[HDR frame side-data receipt](HDR-SIDE-DATA-RECEIPT.md): actual lossless
HEVC concatenation preserves all eight 10-bit decoded frames, PTS and
stream color fields, while mastering peak or MaxCLL/MaxFALL changes at the
fifth frame. The bounded receipt identifies the exact first difference;
it checks reported declarations, not display tone mapping.

### An HEVC MP4 tag is not evidence of its NAL placement

A delivery may explicitly require `hvc1`, complete configuration
parameter-set arrays (VPS/SPS/PPS), and no VPS/SPS/PPS in the selected
video samples. Merely relabelling an `hev1` file can change the
FourCC and configuration completeness flags **without changing the
in-band NAL units**. Native FFmpeg 7.1.6 / libx265 control:
a silent 96×64, 8-frame synthetic test pattern encoded with repeated
headers, then stream-copied into two variants.

| File | Video tag | In-band VPS/SPS/PPS counts | Decoded frames and PTS | Strict policy |
| --- | --- | --- | --- | --- |
| Original repeated headers | hev1 | 1 / 1 / 1 | identical | reject |
| Tag-only remux | hvc1 | 1 / 1 / 1 | identical | reject |
| Filtered native control | hvc1 | 0 / 0 / 0 | identical | accept |

The first two have byte-identical ordered packet hashes, PTS/DTS and
durations; the third changes packet bytes but retains identical
decoded frame records. This controlled comparison does not show
actual playback on Apple devices or all HEVC decoders, nor does it
suggest removing parameter sets from arbitrary files (their configuration
can change over time). The filtered control is known synthetic data.

The [HEVC sample receipt](hevc_sample_entry_receipt.py) checks this
explicit local policy, not complete standards conformance. It requires
an ordinary nonfragmented MP4 with a selected FFprobe-visible HEVC
`hvc1` or `hev1` video stream. It reads the reported configuration
record, validates length-delimited NAL headers and the configuration
VPS/SPS/PPS counts/completeness flags, and reads actual packet byte
ranges from the file. Each byte range must hash exactly to the native
reported packet digest; all selected reported packets are inspected,
not just the first packet. If the report/offsets or configuration are
unavailable it refuses rather than guess. Bounded trusted quiet
files: 512 MiB, up to 100,000 packets, up to 16 MiB each.
No full bitstream, parameter-set evolution, sample-description
switching, fragmented MP4, encryption, device compatibility or
encoder correctness proof. No file is modified.

```sh
python -B hevc_sample_entry_receipt.py delivery.mp4 --video-index 0
python -B -m unittest test_hevc_sample_entry_receipt -v
```

Exit 0: declared policy met; 1: declaration/placement differs; 2:
unavailable or invalid evidence. The native replay checks actual
CLI exits, decoded frame equality and packet-hash controls;
the pure parser also tests bounded lengths and malformed inputs.

### Equal HEVC packets and correct hvc1 placement can hide different SPS bytes

A second independent property is the exact approved configuration
parameter arrays. Native FFmpeg 7.1.6 stream copy with
`hevc_metadata=colour_primaries=9:transfer_characteristics=16:matrix_coefficients=9`
changes the SPS video usability/color declarations of an already
`hvc1` synthetic file. Both clips meet the preceding placement policy
with no in-band VPS/SPS/PPS; their packet data hashes, ordered timestamps,
durations and decoded frame records agree exactly. The approved VPS
and PPS hashes still match; **only SPS (NAL type 33) differs**.
This is an intentional native metadata edit, not a defect or a claim
that the pictures look identical after display color processing.

For a workflow requiring exact unchanged parameter arrays,
[the parameter contract](hevc_parameter_contract.py) captures a small
versioned JSON witness from a separately hash-approved input file,
then verifies a recipient file against that independently retained
contract SHA-256:

```sh
python -B hevc_parameter_contract.py capture approved.mp4 --require-source-sha256 SOURCE_HASH --out parameters.json
python -B hevc_parameter_contract.py verify parameters.json candidate.mp4 --require-contract-sha256 CONTRACT_HASH
```

The contract pins the selected video ordinal, NAL length field width
and ordered SHA-256 roster of VPS/SPS/PPS NAL bytes, including count
and exact identity; it requires the existing hvc1 placement policy at
capture and verification. It does not compare unrelated config arrays
or overall extradata, prove sample-description switching, or validate
actual syntax semantics/decoder compatibility. It is a preapproved
exact-declaration check, not a mechanism for automatically altering
color or decoding metadata. Output capture is exclusive and no source
or candidate is modified. A contract hash establishes evidence
identity, not provenance or authority by itself. Exit 0 matches,
1 differs, 2 unavailable or invalid evidence.

Native tests include exact remux acceptance, changed SPS rejection,
wrong source/contract pins and original source preservation; equal
packet bytes and decoded frame hashes are independently reproduced.

```sh
python -B -m unittest test_hevc_parameter_contract -v
```

### Check a whole HEVC delivery roster without silently losing failures

For multiple videos, [the batch command](hevc_parameter_batch.py)
checks separate independently retained parameter contracts against
an explicitly approved CSV. Rows are never inferred from the files
that happen to arrive. The CSV header is:

```csv
id,contract_path,received_path,contract_sha256
clip01,approved.json,clip01.mp4,CONTRACT_HASH
```

```sh
python -B hevc_parameter_batch.py plan.csv approved-contracts received-videos --require-manifest-sha256 PLAN_HASH
```

Use separate trusted quiet ordinary directories, relative paths and
an independently retained manifest SHA-256. At most 32 rows.
The selected stream is pinned by each compact contract. A missing
contract/video or unavailable native probe is listed as unverified;
known changed parameter bytes and placement violations are kept as
differences. A match binds the received file SHA-256 so that subsequent
delivery acceptance can check the same bytes; it is not a video
authenticity or complete playback-quality claim. Original sources,
contracts and videos are never changed.

Actual native FFmpeg controls verify success-only (exit 0), a batch
with exact SPS drift and in-band parameter placement differences
(exit 1), and a five-row batch adding a missing delivery and a missing
contract (exit 2). In the final receipt, all five IDs remain and the
two known differences are **not** suppressed by unavailable evidence.
The wrong-placement control explicitly encodes repeated headers as
hev1 and then stream-copies with the hvc1 tag. This qualifies the
negative file before batch checking; direct hvc1 encoding in a
different FFmpeg version may already normalize parameter placement.
The source and received SHA-256 hashes remain unchanged.
The bounded manifest also rejects duplicate IDs/paths, conflicting
contract pins, escaping paths and incorrect manifest pins.

```sh
python -B -m unittest test_hevc_parameter_batch -v
```

### Try the HEVC delivery checks in a single native command

Python 3.10+ and FFmpeg/FFprobe with libx265; no Python dependencies
or network:

```sh
python -S -B try_hevc_delivery.py
```

The trial creates silent test-pattern files in its own temporary
directory. It first qualifies an actually incorrect placement fixture
by encoding hev1 with repeated parameter sets and stream-copy relabeling
to hvc1. It captures a source-pinned contract; actual batch CLIs
produce exits 0, 1 and 2. The changed SPS has equal decoded frame records,
while the placement control fails separately. The four final IDs
include a missing delivery, and every original file and contract stays
unchanged. Results are fictional delivery controls, not a claim of
compatibility with a particular playback device.

### Exact fractional duration tolerance

Time comparisons can pass when the actual difference is outside the
declared mathematical tolerance. [pytest #15779](https://github.com/pytest-dev/pytest/issues/15779)
reports that `timedelta` multiplication rounds a sub-microsecond relative
tolerance. With actual pytest 9.2.0, a 600 μs reference and 601 μs actual
value pass at relative tolerance 0.001, even with explicit zero absolute
tolerance. The exact decimal tolerance is 0.6 μs.

The [native replay](pytest_duration_band_replay.py) compares 105,021 synthetic
pairs: references from −2,500 to 2,500 μs, deltas −3 through 3 μs,
three decimal relative tolerances, and explicit zero absolute tolerance.
The pinned implementation accepts 11,004 pairs outside the exact band;
none of the mathematically accepted pairs are rejected in this sweep.
See [recorded results](observed-pytest-duration-band.json). This is a bounded
version-specific test, not a claim about arbitrary pytest input types.

The independent [duration-band receipt](duration_band_receipt.py) consumes
integer-microsecond measurements as **decimal strings** and decimal
tolerances as strings. Acceptance uses exactly
`abs(actual-reference) <= max(abs(reference)*rel, abs_us)`, inclusive and
without rounding intermediate tolerances. Row identity and an independently
approved SHA-256 pin are required.

```json
{"schema":"cadencewitness.duration-band.v1","rows":[{"id":"frame-a","expected_us":"600","rel":"0.001","abs_us":"0"}]}
```

An observed manifest has the same schema and `id` with
`"actual_us":"601"`. Verify:

```sh
python -S -B -m duration_band_receipt approved.json observed.json --require-approved-sha256 PIN
```

Exit 0 means every declared duration is inside its exact band, exit 1
identifies missing/out-of-band rows or additional identities, exit 2 rejects
invalid evidence. This example exits 1. The measurement itself must be
independently observed; this does not repair clock precision already lost,
measure latency, or align streams.

Run the native version-specific study with pytest 9.2.0 installed:
`python -B pytest_duration_band_replay.py`.

[Static HDR10 SEI placement diagnostic](HDR-SEI-PLACEMENT.md):
native FFmpeg remuxes can share decoded frames, HDR values, exact
configuration and hvc1 acceptance while differing in sample-level
static metadata duplication. The new narrow check identifies the
difference without claiming HLS validation.

[Clean-aperture declaration receipt](CLEAN-APERTURE-RECEIPT.md):
four original silent MP4 controls retain identical packets, timestamps
and uncropped RGB bytes, yet container-aware cropping changes content.
Compare exact declared aperture rationals and signed offsets.

### Approve exact video slots in a batch before delivery

```sh
python -S -B timeline_batch_receipt.py plan.json approved-clips received-clips --require-manifest-sha256 APPROVED_SHA256
```

Create an independently approved JSON array with entries like
`{"id":"001","reference":"scene-01.mp4","candidate":"scene-01.mp4","reference_sha256":"<64 lowercase hex characters>"}`.
Save the manifest digest before examining the delivery. Use separate, quiet
reference and recipient directories. The read-only batch invokes the existing
native timeline receipt on each slot, requiring exact decoded frame sequence,
rational PTS, reported duration and geometry. Every selected reference is
hashed before and after. Missing files, stale reference pins and unavailable
native evidence remain unverified instead of disappearing from the batch.
Exit 0 means all approved slots match, 1 means known differences only, 2 means
unverified evidence exists. It never retries, moves, encodes or deletes files.

Native FFmpeg produces three tiny silent original color clips with matching
timelines. A wrong clip in slot 2 (same frame count, PTS and duration) is
reported as different; a missing slot 3 is unverified. After separately
supplying slot 3, only slot 2 differs; with the correct slot 2 delivered, all
match. A changed independent reference is unverified. Run
`python -S -B -m unittest test_timeline_batch_receipt -v`.
This checks selected video stream zero only; use a separate inventory or byte
receipt for unexpected files, packaging or audio. Exact frame matching is not
a general perceptual-quality or playback guarantee. Trusted local files only;
no atomic filesystem snapshot.

### The actual video selected can change despite unchanged explicit tracks

[Flat alpha composite receipt](FLAT-ALPHA-RECEIPT.md) checks an approved constant-color overlay and its rotated mask without trusting native blend output.

[AV source receipt](AV-SOURCE-RECEIPT.md) checks independently approved video and audio input identities after a merge.

[Native video role replay](VIDEO-ROLE-REPLAY.md) uses two fictional short
FFV1 video tracks. A stream-copy remux preserves both frame identities
but changes FFmpeg's automatic selection when the default declaration
changes. Explicit reorder with identity-bound default preserved passes;
missing or duplicate identities are not silently accepted. A read-only
local CLI observes installed FFmpeg behavior without guessing player
selection rules.

### A cover-only MP4 can contain a video stream but no ordinary video

[Native presence receipt](VIDEO-PRESENCE-RECEIPT.md) distinguishes the
installed FFmpeg/FFprobe `v` and `V` stream rosters and actual bounded
decoded frame minimum. Six native CLI controls separate a cover-only
file, an audio-only file, an ordinary one-frame clip, a static multi-frame
clip and a video plus cover. No audio/video content is exposed.

### Cross-format animation delays

[Guarded animation export](GUARDED-ANIMATION-EXPORT.md): stage, verify and publish a new file only when source/option pins and pixel/timing delivery agree. 13 native controls include a competing destination writer.

[Animation option preflight](ANIMATION-OPTION-PREFLIGHT.md): 70 native exports; 28 missing-option exceptions and 14 deliberately different surplus options silently ignored.

[Native WebP/GIF/APNG replay](ANIMATION-DELAY-RECEIPT.md): identical
decoded color frames, but ordinary GIF export loses up to 24 ms
of declared duration in the tested profiles. An explicit nearest
cumulative delay proposal limits boundary error to 5 ms when
representable; verifies final declarations, not real playback timing.

[WAV cue marker receipt](WAV-CUE-RECEIPT.md): verify stored edit marker offsets independently of exact PCM samples.

[WAV sampler loop receipt](WAV-LOOP-RECEIPT.md): check repeat-region records separately from exact PCM.

[HLS WebVTT segmented cue receipt](HLS-VTT-RECEIPT.md): full interval and per-segment membership independent of transcript.

### Adaptive exact short-gap search

The development count solver first checks whether the minimum-gap
constraint is feasible without any relaxed gaps. If not, it widens
the reconstruction-state budget geometrically up to the caller's
declared maximum. Each state with k relaxations depends only on k
and k−1 from the preceding callback, so a narrower successful run has
the same optimal count and choices as the full-budget run. A refusal
still reports the declared budget plus one as the certified lower
bound. Worst-case time remains bounded by the original state budget.

```sh
python -S -B benchmark_short_budget.py
```

On Python 3.12.16 two original 10,000-point exact-clock fixtures
and maximum short-gap budget 32 produced identical previous/current
complete witness reports: zero short gaps took 1.059→0.085 seconds,
three short gaps took 1.155→0.241 seconds in one local run.
The benchmark verifies witness values against exact invented
timestamps; the independent discrete oracle and budget checks
remain part of the tests. No measured device clocks or performance
guarantee are implied.

### Strict elapsed presentation limit
[Exclusive duration receipt](STRICT-MOVIE-DURATION.md): native 23.976 fps
frame-count, exact-60 PCM and leading empty-edit controls distinguish the
final picture start, decoded end and movie-track clocks.

[Staged PCM WAV delivery](STAGED-PCM-WAV.md): Run `python -S -B try_staged_pcm_wav.py` for ten actual local outcomes; 48 separate mocked-event comparisons demonstrate why successful terminal delivery must precede replacement of an existing audio file.

- [Owned frame metadata snapshot](FRAME-METADATA-SNAPSHOT.md): detach an opaque editable animation frame before metadata reads can restore the original pixels; 72 local native/control comparisons across two Pillow releases.

- [Seek frame identity](SEEK-FRAME-RECEIPT.md): distinguish actual decoded frame labels after shuffled exact-time seeks from continuous playback.

[Scene transition partition receipt](SCENE-PARTITION-RECEIPT.md): 12 native synthetic slide recordings show why detected internal cuts alone omit endpoint frames.

[GIF grayscale frame receipt](GIF-GRAY-FRAME-RECEIPT.md): same legacy reader settings can return different channel layouts during iteration.
