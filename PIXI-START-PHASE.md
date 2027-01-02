# Started versus manual ticker: count is not cadence

Motivation: [PixiJS #12440](https://github.com/pixijs/pixijs/issues/12440)
and the currently unmerged [candidate #12441](https://github.com/pixijs/pixijs/pull/12441).
A frame-rate cap can yield the expected callback count yet uneven gaps.
Manual updates and the normal start path seed the gate differently.

`replay-pixi-start.mjs` runs the actual three source files from released
v8.24.0 (faa85b9) and candidate 0494d95, requiring their exact SHA-256
hashes before import. It provides only a disposable synthetic clock and
queued animation-frame callbacks. The same 600 post-bootstrap 60 Hz
timestamps are used for a 30 FPS cap, with three initial clock phases,
three timestamp precisions, and two start paths: 36 runs, 21,600 updates.
Manual bootstrap callbacks are separately counted. The reported gap
histogram includes the first gap from the bootstrap anchor at index zero.

| Implementation | Start path / seed | Timestamp rounding | Callbacks | Gap counts (1 / 2 / 3 refreshes) |
|---|---|---|---:|---:|
| release | started / 1000 | 0.1 ms | 294 | 0 / 282 / 12 |
| candidate | manual / 1000 | 0.1 ms | 300 | 0 / 300 / 0 |
| candidate | started / 1000 | unrounded | 300 | 0 / 300 / 0 |
| candidate | started / 1000 | 0.1 ms | 300 | 100 / 100 / 100 |
| candidate | started / 1000 | 0.001 ms | 300 | 100 / 100 / 100 |
| candidate | started / 999.95 | 0.1 ms | 300 | 0 / 300 / 0 |

The candidate recovers the intended callback total in this synthetic
experiment, but that total alone cannot certify ordered pacing.
A small startup-phase change also changes the gap distribution.
Neither quantized input stream is a measured real browser clock.
This does not establish a regression in an actual game, a supported
API guarantee of equal callback gaps, or a reason to loosen rounding
tolerance. No upstream source or PR is changed.

Run Node 24.24.0 with the two pinned source checkouts:

```sh
node --experimental-transform-types replay-pixi-start.mjs /path/to/release /path/to/candidate > actual.json
cmp actual.json pixi-start-observed.json
```

The full observation file includes callback totals, gap counts, initial
deltaMS values, and a hash of the ordered frame/delta/elapsed trace for
each case. It is a local reproducible acceptance experiment, not a
real-device FPS result.
