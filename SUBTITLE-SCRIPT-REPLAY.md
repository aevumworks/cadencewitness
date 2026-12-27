# Same legacy Chinese label, opposite declared scripts

An approved Simplified Chinese track is not interchangeable with another
track merely tagged Chinese in a delivered container. Matroska's
[LanguageBCP47 takes precedence over legacy Language](https://www.rfc-editor.org/rfc/rfc9559.html#section-12).
[MKVToolNix identifies it as `language_ietf`](https://mkvtoolnix.download/doc/mkvmerge.html).
The existing CadenceWitness SubRip role receipt uses the language
projection reported by ffprobe. This experiment measures that
scope rather than claiming universal demuxer behaviour.

With MKVToolNix (mkvmerge and mkvextract), ffprobe and Python:

```sh
python -S -B subtitle_script_replay.py
```

Or specify paths to trusted mkvmerge and mkvextract with their
respective `--mkvmerge` and `--mkvextract` options. The script creates
two original silent subtitle-only Matroska tracks containing one
distinct simplified/traditional cue at 0–1 seconds. It independently
reads approved packet identities and times, then actually extracts
each native MKVToolNix track ID to an SRT and verifies the exact cue
identity, rather than matching by language or assuming ID equals
ffprobe ordinal. Default and forced flags are checked per cue in both
tools.

| Case | Preferred declarations by approved cue | ffprobe legacy `chi` role receipt | Explicit script receipt |
| --- | --- | --- | --- |
| Correct | zh-Hans / zh-Hant | matches | matches |
| Swapped declarations | zh-Hant / zh-Hans | matches | differs |
| Reordered tracks | zh-Hans / zh-Hant | matches | matches |
| Legacy-only | absent / absent | matches | unverified |

All four cases match the two independently approved cue packet identities,
timestamps and default/forced flags. In this actual
[recorded output](subtitle-script-observed.json), MKVToolNix 92.0 sees the
script-specific declarations, whereas ffprobe 7.1.6 exposes `chi` in all
cases. Legacy-only is **script not evidenced**, not wrong Chinese
content. Labels are authored independently; the example does not infer
script from cue characters, normalize BCP 47 tags generally, or
predict player selection/appearance.

The demo changes no core prerequisites and does not contact any service,
use actual customer media, contain music or voice, or claim a bug in all
FFmpeg releases. Only temporary invented subtitle files are created.


## Actual FFmpeg stream copy can remove the preferred declaration

With the same tools plus FFmpeg and mkvpropedit, run:

```sh
python -S -B subtitle_script_remux_replay.py
```

This second replay starts with the **correct** two-track original and
uses an actual `ffmpeg -map 0:s -c copy -default_mode passthrough`
operation on the subtitle-only Matroska file. The approved exact cue
packets, rational timing, default and forced flags, and legacy `chi`
labels still match, yet MKVToolNix reports neither preferred script
declaration on the copy. This is loss of evidence through a real
remux, not the authored swapped-label control above.

| Native stage | LanguageBCP47 by approved cue | Legacy receipt | Script-specific receipt |
| --- | --- | --- | --- |
| Correct original | zh-Hans / zh-Hant | matches | matches |
| FFmpeg stream copy | absent / absent | matches | unverified |
| Separate metadata-restored copy | zh-Hans / zh-Hant | matches | matches |

The repair copies the remux into a **new, fictional file**, binds each
subtitle track ID to its extracted approved cue identity, then uses
mkvpropedit to set the independently approved labels. Never infer
labels or trust a track ordinal alone for real content. It checks cue
identity and flags again after editing. Original and unmodified remux
files remain byte-identical to their earlier hashes. No subtitle
re-encoding is used and no sound/video is present. This does not prove
that all other metadata is unchanged or a player will choose a track.

[Recorded native report](subtitle-script-remux-observed.json) uses
FFmpeg/ffprobe 7.1.6 and MKVToolNix 92.0. The exact outcome is scoped
to these test fixtures and versions, not an assertion that every
FFmpeg version loses the same data.


## Verify a real, independently approved local subtitle package

The optional read-only CLI accepts a contract with explicitly approved
Chinese scripts, relative SRT references, default and forced flags:

```json
[
  {"srt":"hans.srt","language":"zh-Hans","default":true,"forced":false},
  {"srt":"hant.srt","language":"zh-Hant","default":false,"forced":false}
]
```

Save it next to the approved SRTs (not inferred from the delivered
container), then run with a trusted local MKV, Python, FFmpeg/ffprobe
and MKVToolNix:

```sh
python -B subtitle_script_receipt.py approved.json delivery.mkv
```

Optional `--mkvmerge` and `--mkvextract` take paths to trusted local
executables. Output is JSON; exit 0 means the scoped declarations and
cue roles match; 1 means confirmed differences; 2 means unverified
(e.g. missing explicit script, ambiguous/duplicate extracted identity,
disagreement between native tool observations, unsupported subtitles,
or malformed contract). It binds MKVToolNix track metadata to the exact
unique FFprobe packet identity by extracting each track in a private
temporary directory. The legacy projection is reported separately,
not used to infer script. Existing default/forced flags must agree
between both native observers before acceptance. Duplicate contract
members are rejected before reading references. This is intentionally
limited to explicit `zh-Hans` and `zh-Hant`, 1–16 distinct SubRip
tracks, and a recognized local Matroska container with `.mkv` suffix.
Other tags, including region-only Chinese labels, are reported but
unverified in this focused scope, not normalized or guessed.

The actual CLI test covers correct, reordered, swapped, legacy-only,
wrong flags, ambiguous duplicate, actual FFmpeg stream copy and
explicitly restored copy with expected exit codes 0/0/1/2/1/2/2/0.
Input and reference file hashes remain unchanged across every review.
No media is modified or published; this is not a validator of visual
appearance, translations or player selection.


### Review a batch with explicit per-input identities

When delivering several videos or subtitle packages, keep a JSON list
of up to 64 planned candidates and independently approved contracts
(relative paths are resolved from the manifest directory):

```json
[
  {"id":"001","contract":"episode01/approved.json","candidate":"episode01/output.mkv"},
  {"id":"002","contract":"episode02/approved.json","candidate":"episode02/output.mkv"}
]
```

Run `python -B subtitle_script_batch_receipt.py plan.json` with the same
native tools. It does not scan directories, write reports into them,
repair media, or infer script labels. Duplicate IDs, duplicate resolved
candidate paths and ambiguous JSON members are refused before native
checks. Individual reviews run sequentially; a missing or unsupported
candidate produces an explicit unverified row rather than interrupting
or silently dropping that input. The result records all input IDs in
three separate lists: matches, differs and unverified. Aggregate exit
0 means all match, 1 means confirmed differences with no unverified
items, 2 means at least one unverified item or invalid manifest; the
per-input lists still report both confirmed differences and unverified
items in a mixed batch.

The native test observes a missing candidate first, a swapped-script
file, a legacy-only file and a correct file last: exit 2 with all four
rows present, separate missing/legacy and swapped IDs, and unchanged
input hashes. A confirmed-only failure exits 1; all-match exits 0.
This is a local acceptance receipt, not an atomic snapshot, proof of
physical file uniqueness, retry authorization or publish workflow.
