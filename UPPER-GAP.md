# Exact upper-gap count under timestamp uncertainty

Given closed intervals [L_i, U_i], choose a nondecreasing latent sequence
x_i inside them. For a nonnegative threshold T, count the gaps strictly
larger than T. A gap equal to T is not late. The objective is the minimum
count over **all** compatible sequences.

## Certificates in both directions

Let P_i be the largest lower endpoint through sample i. If P_i exceeds U_i,
the sequence is inconsistent independently of the gap cap. Otherwise keep
the reachable prefix interval [P_i, M_i] under the cuts already chosen.
With no new cut, its upper endpoint is min(U_i, M_(i-1) + T) because the
incoming gap must lie in [0,T]. If M_(i-1)+T is below P_i, rejecting the gap
cap at this edge resets the reachable range to [P_i,U_i]. In this case
P_i equals L_i, since the previous prefix minimum was at most M_(i-1).

The active upper endpoint has an anchor j, so before the cut
M_(i-1) = U_j + (i-1-j)T. Therefore L_i − U_j > (i−j)T. At least one
edge in [j,i] must be long in **any** reconstruction. After a cut the
new anchor cannot precede i, making these certificate intervals edge-disjoint.
Their count is a lower bound. Starting at the final maximum and stepping
backward with x_i = min(M_i, x_(i+1)) constructs a permissible witness with
no additional cuts. Hence the lower bound is attained. A certificate span
is not necessarily a unique late edge. The implementation takes linear
many exact rational operations and O(n) storage for the reconstructions.

## Pinned PixiJS replay, not a browser benchmark

Reuse the synthetic 60 Hz input from the repository's [pinned replay](README.md#replaying-production-ticker-code-with-a-synthetic-clock):

```sh
git clone --depth 1 --branch v8.23.0 https://github.com/pixijs/pixijs.git /tmp/pixi-upper
node --experimental-transform-types replay-pixi.mjs /tmp/pixi-upper 30 --trace |
  python3 -B analyze_pixi_long.py | diff -u pixi-v8.23.0-30-upper-gaps.json -
```

The replay runs unmodified PixiJS Ticker source (commit
`1e707686d00a2a8cd6432b047e56034fc7e7a909`, checked by the harness).
The threshold 100/3 ms is an **analyst-selected** two-refresh interval,
not a contract implied by maxFPS. There are 1,788 gaps from 1,789 callbacks.
611 printed gaps exceed it if treated as exact. These are the counts under
explicit uncertainty assumptions:

| Error envelope | Individual pairs certainly long | Exact minimum globally |
| --- | ---: | ---: |
| ±0.5 ms | 23 | 23 |
| ±9 ms | 0 | **11** |
| ±17 ms | 0 | 7 |
| ±26 ms | 0 | 5 |
| ±34 ms | 0 | 4 |

The wide envelopes stress the algorithm; they do not estimate a browser's
clock accuracy. The 11 is not a count of dropped displayed frames, or a
guarantee about which adjacent pairs are late.

## Verification

`python3 -B -m unittest -q` includes 40,000 combinations of four arbitrary
closed integer windows and thresholds 0 through 3. An independent endpoint
dynamic program scores all feasible integer endpoints. Flooring a real
solution preserves the integer windows, nondecreasing order and every gap
already satisfying the integer cap, so the integer oracle is exact on
these fixtures. Each reported witness and disjoint span is checked.
