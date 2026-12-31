# Preflight exact animation option rosters

A short per-frame option list can fail during export with an
unhelpful IndexError. A long list may succeed but silently discard
an intended option. See ordinary upstream
[Pillow issue #11198](https://github.com/python-pillow/Pillow/issues/11198).

## Native evidence

Pillow 13.0.0 generated 70 distinct synthetic animation export cases:
GIF duration/disposal, APNG duration/disposal/blend, WebP duration,
AVIF duration; 3 and 5 distinct RGBA source frames; scalar, empty,
short, exact and long lists. All 28 empty/short lists raised
IndexError. All 14 scalar and 14 exact-list cases encoded the intended
source-frame count. All 14 long lists also succeeded. In paired
exact/long exports the surplus value was deliberately different;
all 14 complete output byte sequences were identical to the exact
lists, independently establishing that the tested surplus was ignored.
This is synthetic native evidence, not a claim about every GIF/APNG/WebP/AVIF.

## Preflight before export

Prepare an independently counted source-frame roster and describe
supported options:

```json
{"format":"GIF","source_frames":3,"options":{"duration":[100,200,300],"disposal":1}}
```

```sh
python -S -B animation_option_preflight.py plan.json --require-plan-sha256 APPROVED_PLAN_SHA256
```

A scalar integer is accepted as a repeated value; a JSON array must
have exactly one value per declared source frame. Each problem reports
the option name and actual/expected cardinality. Exit 0 = ready
within this preflight's scope; 1 = option contract differs; 2 =
unsupported or unavailable input. A caller must actually stop the
export on an unsuccessful preflight. The tool reads the plan only.

Scope: explicit supported options, nonnegative bounded integer
durations in milliseconds (not a promise about format-specific
timing/encoder range), GIF/APNG disposal and APNG blend integers,
ordinary animations without APNG default-image special handling.
An independent source count is required; this does not inspect the
original frames or guarantee that encoders retain all frames,
particularly when identical frames are coalesced. Check delivery
with the existing [animation timing and delivery receipts](ANIMATION-DELAY-RECEIPT.md)
as appropriate. The strict long-list rejection is intentional,
rather than silently truncating approved data.

## Replay

```sh
python -S -B -m unittest test_animation_option_preflight
python -m pip install Pillow==13.0.0
python -B animation_option_replay.py
```

Six real CLI controls and the 70 native exports are reproduced.
Only synthetic solid-color frames are generated, without external
media, accounts or API calls.
