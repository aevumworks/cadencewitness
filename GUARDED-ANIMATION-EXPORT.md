# Guarded local animation export

Connect the independently approved source, per-frame option
[preflight](ANIMATION-OPTION-PREFLIGHT.md) and native
[delivery receipt](ANIMATION-DELAY-RECEIPT.md) in one local operation.
Do not publish an incomplete or incorrectly timed result.

## Usage

Start from a trusted opaque animated GIF, APNG or WebP source.
Independently pin the source file SHA-256 and approve a JSON export
plan including an explicit output loop declaration:

```json
{"format":"PNG","source_frames":4,"loop":0,"options":{"duration":[17,33,41,59]}}
```

For this example, the durations must actually match the approved
source. Pin the plan's file SHA-256. Install Pillow 13.0.0 and run:

```sh
python -B guarded_animation_export.py approved.webp plan.json delivered.png --require-source-sha256 APPROVED_SOURCE_SHA256 --require-plan-sha256 APPROVED_PLAN_SHA256 --mode exact
```

Use an existing output directory and a new destination name. For a
GIF, either require exact timing or explicitly choose cumulative/constrained
GIF quantization and provide the corresponding approved duration list.
The guard never silently selects a timing policy.

1. Check option cardinality before opening or exporting source media.
2. Check the independently pinned source frame roster.
3. Write a temporary sibling staging file; verify opaque playback
   frame dimensions, ordered RGBA pixels and selected timing policy
   against the source, plus the explicit Pillow output loop declaration.
4. Only on a passing receipt, create the new name using a local
   hard link, without replacing an existing destination. Clean up the
   owned staging directory; a cleanup problem after a successful
   publication is reported as a warning.

Exit 0 = published; 1 = preflight/source-roster/delivery disagreement;
2 = unavailable evidence, unsupported input/filesystem or name conflict.
An existing destination is never opened for writing. Use a trusted,
stable local filesystem supporting hard links (for example normal
NTFS or ext4; unsupported filesystem operations fail closed). No
overwrite, remote publication, or external service is performed.

Scope: opaque included-frame animations bounded by the existing
native receiver (source/output 16 MiB, 2–256 frames, pixel budget).
GIF/APNG/WebP only; explicit integer milliseconds (not a guarantee
that arbitrary delays are representable), supported per-frame encoder
options, explicit Pillow loop integer. Loop declaration comparison
does not certify cross-player loop semantics or wall-clock playback
and the source loop is not carried over implicitly.

## Native trial

```sh
python -S -B -m unittest test_guarded_animation_export
python -B guarded_animation_trial.py
```

13 local synthetic controls: exact APNG, explicit changed loop declaration,
exact WebP and quantized GIF succeed. Short/long options, incorrect
declared roster, wrong delay, GIF exact-timing mismatch, existing
destination, wrong source/plan pins and a competing destination
created just before the atomic name creation remain unpublished.
The competing writer retains its bytes. Source and plan bytes remain
unchanged, and owned staging directories are removed. No external
media or music is used.
