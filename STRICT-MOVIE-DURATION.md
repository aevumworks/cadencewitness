# Under 60 seconds is an exclusive presentation bound

A final picture can start before 60 seconds while the complete movie
ends at or beyond the cap. On four actual tiny synthetic MOV exports,
FFmpeg 7.1.6 used a 240,000 Hz movie/video clock and 24,000/1,001 fps.
All four final picture starts are below 60 seconds.

| Native case | Raw edited movie end (seconds) | Result for <60 |
| --- | ---: | --- |
| 1,438 pictures | 59.976583333… | Pass |
| 1,439 pictures | 60.018291667… | Fail |
| 1,438 pictures + leading 25 ms empty edit | 60.001583333… | Unavailable: decoded end disagrees |
| 1,438 pictures + 2,880,000 silent PCM samples at 48 kHz | 60 exactly | Fail |

The leading edit is particularly useful: actual ffprobe 7.1.6 format
duration is 59.976583, even though the raw movie clock is beyond 60.
Its last decoded frame duration is shorter than the edited track's
declared duration. The reader explicitly refuses to pass conflicting
evidence. Both remux controls have the same video packet-payload SHA as
the first movie. This is an actual local case, not a claim about a
festival's upload validator or a particular editing application.

The [QuickTime track duration reference](https://developer.apple.com/documentation/quicktime-file-format/track_header_atom/duration)
and [file format specification](https://developer.apple.com/standards/qtff-2001.pdf)
describe movie-clock track durations and edit lists. The comparator reads
unit-rate edits, movie and track/media headers, and then corroborates
selected decoded frame ends with ffprobe. It uses an exclusive exact
rational predicate, no rounding to milliseconds.

```sh
python -S -B strict_movie_duration.py movie.mov --exclusive-limit-seconds 60
```

Exit 0 verified strictly below, 1 verified at/above, 2 unavailable or
conflicting. The reported movie clock, selected track edited end,
decoded last-frame start/end, and ffprobe format duration remain
distinct. Scope: trusted bounded unfragmented files, exactly one
enabled video and optional PCM16LE audio, only full-duration
unit-rate edits with optional leading empty edit, contiguous decoded
frames. Unsupported extra/disabled tracks, arbitrary trim/preroll,
AAC priming, gaps, timed text and uncertain edits are unavailable,
not silently ignored. FFprobe required. No file modification or
player-behavior guarantee.

Native replay:
```sh
python -B strict_movie_duration_replay.py
python -B -m unittest test_strict_movie_duration -v
```
[Actual native observation](strict-movie-duration-observed.json).
No real footage, music or speech: generated black frames and zero PCM.
