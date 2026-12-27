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
