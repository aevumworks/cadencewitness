# Real-trace case study: rounded Chrome DevTools callback markers

**In this recorded trace, looking at the entire sequence certifies two
more late callback gaps than inspecting neighbors in isolation.**

## Reproduce (Python standard library only)

```sh
curl -fLsS 'https://raw.githubusercontent.com/ChromeDevTools/devtools-frontend/f0b2c5af69ddbf766b95bef15bcce6feeb934352/front_end/panels/timeline/fixtures/traces/threejs-gpu.json.gz' -o /tmp/devtools-threejs-gpu.json.gz
python3 -B analyze_devtools.py /tmp/devtools-threejs-gpu.json.gz |
  diff -u devtools-threejs-gap-study.json -
python3 -B -m unittest -q
```

The script verifies the compressed hash before decoding and checks the
hash of ordered extracted offsets. The third-party capture is not
vendored. The [fixed upstream fixture index](https://github.com/ChromeDevTools/devtools-frontend/blob/f0b2c5af69ddbf766b95bef15bcce6feeb934352/front_end/panels/timeline/fixtures/traces/README.md)
describes the file as a trace with substantial GPU activity. This case
study does not analyze GPU activity.

## What was measured

One public fixture, one Three.js cloth animation callback chain: 63
nested `FunctionCall` start markers associated with consecutive
`FireAnimationFrame` IDs 262–324, hence 62 gaps. Each recorded callback
also contains a request with the next ID; the last request's subsequent
fire is outside the selected sequence. These are **recorded JavaScript
callback trace markers**, not a requestAnimationFrame callback argument,
ground-truth device time, or presented frames.

Subtract the first marker (fixed at relative zero), then round offsets
to whole milliseconds using integer-microsecond half-up rounding. For
a printed offset q in microseconds, the original integer tick lies
in [q−500,q+499]. The threshold is strictly exceeded only if a gap is
greater than it. Both example thresholds below are exploratory, not a
measured display period or a promise made by the browser.

| Upper threshold | Raw µs markers | Naive from printed ms | Proven pair by pair | Exact joint minimum | All attainable counts |
| --- | ---: | ---: | ---: | ---: | --- |
| 50.05 ms | 58 | 56 | 45 | **47** | **47–60** |
| 50.00 ms | 58 | 56 | 56 | 56 | 56–60 |

The two [extra spans](devtools-threejs-gap-study.json) are the printed
triples 2480/2531/2582 ms and 3215/3266/3317 ms. Each neighboring
pair could fit within 50.05 ms by itself, but the endpoints need
at least 101.001 ms and two compliant gaps allow at most 100.100 ms.
Their edges are disjoint from one another and from the individually
provable gaps. The minimum is attained by a reconstruction; an
independent integer DP checks which counts are attainable. That DP uses
only the earliest and latest reachable endpoint for each exact count;
its implementation is restricted to ordered, strictly separated boxes.

## Controls

- A wider symmetric closed interval [q−500,q+500] gives the same
  minimum at 50.05 ms, but changes the minimum at **exactly 50.00 ms
  from 56 to 47**. Endpoint convention is part of the input, not a rounding
  implementation detail. Compare both rows before interpreting a count.
- Move the millisecond rounding grid across all 1,000 microsecond phase
  shifts at 50.05 ms while holding the same raw markers fixed. The joint
  analysis proves two extra gaps in 746 phases, one extra in 203, and
  ties in 51. These are **repeated transformations of one capture**,
  not independent recordings or an estimate of how common the effect is.
- The 58 from the raw trace is not recoverable from the coarse data
  alone. The count range is exactly what the specified rounding model
  permits, not an uncertainty estimate for the instrument itself.
