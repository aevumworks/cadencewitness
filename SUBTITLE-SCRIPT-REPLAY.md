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
