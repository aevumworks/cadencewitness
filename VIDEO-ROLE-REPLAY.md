# Video track identity and automatic selection are different

FFmpeg's [stream selection documentation](https://ffmpeg.org/ffmpeg.html#Stream-selection)
describes automatic and explicit stream mapping. In a native FFmpeg 7.1.6
Matroska trial, two silent FFV1 tracks contain original generated red (96×64)
and blue (192×128) frames. Both have six frames at 6 fps. With the red track
declared default, FFmpeg automatically selects it despite the smaller size.
Remuxing without re-encoding changes only the default-track declaration or
the track order. Both explicit RGB24 frame identities remain unchanged
in the first four candidates, yet the default-selected output changes.

| Candidate | Explicit approved frame identities | Automatic selection | Receipt |
| --- | --- | --- | --- |
| Copy | both | red | 0 |
| Reordered, default retained | both | red | 0 |
| Blue declared default | both | blue | 1 |
| No default | both | blue | 1 |
| Red duplicated, blue missing | ambiguous/missing | red | 2 |

These are fictional controlled files, not a universal selection model or a
claim that FFmpeg has a bug. The tool measures actual installed FFmpeg
behavior with the chosen output settings rather than assuming every player
uses the same policy.

```sh
python -S -B video_role_replay.py
# For independently approved trusted short FFV1 sources:
python -S -B video_role_receipt.py approved.mkv received.mkv --primary 0
```

The primary is a zero-based video-stream ordinal in the reference, which
must be uniquely default and actually selected by the same FFmpeg
command. The receipt decodes each explicit track with no autorotation
to RGB24 SHA-256 frame hashes, ordered with dimensions and count, and
separately decodes the automatic video selection. It rejects duplicates
as ambiguous rather than matching by order, and reports only ordinals
and status. [Recorded native observations](video-role-observed.json).
The reference and candidate bytes are unchanged in the experiment.

Scope: quiescent trusted local files, at most 128 MiB, eight ordinary
FFV1 video tracks, 512×512 dimensions, 120 decoded frames per track.
A 121st frame rejects rather than accepting a truncated prefix. This
is not a timing, orientation, display color, audio, subtitle, arbitrary
codec, file-integrity or universal player-equivalence check. No network
or commercial media is used.
