# Two-sided spacing: can separate optima coexist?

For a nondecreasing trace inside independent closed timestamp windows, with
a fixed allowed gap band [m,M] and 0 ≤ m ≤ M, the exact minimum number of
out-of-band edges is **the minimum short count plus the minimum long count**.
This identity is about the same latent trace, not just two separate existence
results. Any short-optimal and long-optimal masks can be combined.

```sh
python3 -B band.py --error-ms .5 --min-gap-ms 2 --max-gap-ms 3 .5 .5 9.5 12.5
```

The example returns one necessarily short gap and one necessarily long gap,
with a feasible reconstruction witnessing both, for a total of two.
The output shows indices only in that witness; they need not be forced
locations. If the minimum-short search cannot finish below its budget, the
command returns a certified lower bound, not an exact number. Raise
`--short-budget` only as needed. A zero optimum means a compliant
reconstruction exists, not that every reconstruction complies.

## Why the equality holds

Pick a feasible short-only optimal trace and allow its short positions to
have lower gap bound zero instead of m. Pick a feasible long-only optimal
trace and remove the upper cap M at its long positions. Write the combined
per-edge interval as [a_i,b_i], so a_i ≤ b_i always.

From a reachable prefix range [p,q], the next range is the intersection
of [p+a_i,q+b_i] with the next timestamp window (unbounded above when
b_i is absent). The recurrence for p ignores all upper gap caps. Hence
p+a_i never exceeds the next timestamp's upper bound: the short-only
witness proves it. The recurrence for q ignores all lower gap caps;
q+b_i is never below the next window's lower bound, by the long-only
witness. And p+a_i ≤ q+b_i. By induction their intersection is nonempty.
Backtracking constructs the combined trajectory.

Every trajectory needs at least the separate minimum of each violation
type. Short and long are mutually exclusive on an edge, so the sum is a
lower bound. The combined mask gives the matching upper bound. In
particular the two chosen optimal masks cannot overlap, since otherwise
the combined witness would beat that lower bound.

This proof relies on independent timestamp windows and only adjacent
nondecreasing gaps. It is not a result for correlated jitter models or
arbitrary cross-sample constraints. The implementation reuses the
budgeted short-gap search and the linear upper-gap solver. The separate
endpoint oracle in `test_band.py` checks 60,000 small nonnegative
integer cases with both bounds enforced simultaneously. Flooring a real
witness preserves the integer windows, monotonicity, and any satisfied
integer lower or upper gap constraint, so the integer oracle is exact for
these cases.
