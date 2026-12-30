# Verify the origins of the final video and audio streams

[MoviePy #2657](https://github.com/Zulko/moviepy/issues/2657)
reports that merging a video and an audio file without explicit
stream maps can take a track from the wrong source. Both inputs
may contain audio **and** video, even when one is called an audio file.

Using the actual MoviePy source at
[211e4b15](https://github.com/Zulko/moviepy/commit/211e4b15)
and FFmpeg 7.1.6, we created 18 pairs of two-track Matroska files
with tiny generated solid-color FFV1 frames and short FLAC
single-frequency diagnostic signals (not music). The matrix combines
three size pairs, three audio channel-count pairs and two default
disposition pairs. The separate intended video and audio source
streams have distinct decoded identities in every case.

| Actual output | Default selection | Explicit mapping |
|---|---:|---:|
| Both sources correct | 4 | 18 |
| Wrong video, correct audio | 8 | 0 |
| Correct video, wrong audio | 2 | 0 |
| Both sources wrong | 4 | 0 |

Every command completed successfully. Explicit maps bind the video
and audio to the intended input streams independently. This is
evidence for this fixture and installed FFmpeg, not a claim about
all versions, codecs or players. The recorded counts are in
[av-source-observed.json](av-source-observed.json).

```sh
# Example: the audio input is first and the video input is second.
ffmpeg -i audio.mkv -i video.mkv -map 1:v:0 -map 0:a:0 -c copy delivered.mkv
```

## Check a trusted lossless delivery

Approve the source files by SHA-256 and the exact zero-based
stream ordinal *within the respective media type*. Then run:

```sh
python -B av_source_receipt.py video.mkv audio.mkv delivered.mkv --video-ordinal 0 --audio-ordinal 0 --require-video-sha256 VIDEO_SHA256 --require-audio-sha256 AUDIO_SHA256
```

The checker reuses the existing ordered RGB24 FFV1 frame identity
and FLAC PCM sample identity checks. It requires exactly one video
and exactly one audio stream in the result. It rejects incorrect
source pins, unavailable streams and changed media; the output
reports which selected identity matched, not decoded content.
Exit 0 matches, 1 differs, 2 unavailable. Quiescent, trusted local
short inputs only, at most 128 MiB each; FFV1 video at most 512×512,
120 frames per track; 16-bit mono/stereo FLAC, at most 96 kHz and 60s.
This is a decoded-sample identity receipt, not a timing, color,
orientation, subtitle, arbitrary codec or player-equivalence check.
It does not enforce the selected streams in an editor or modify
any input or delivered file.

The default replay uses the equivalent FFmpeg input order and
copy codecs from the MoviePy helper without importing MoviePy.
The optional `--moviepy` switch runs the actual installed helper
(choose the pinned revision and system FFmpeg to reproduce our counts).
CI exercises the explicit maps and actual default selection without
requiring a specific distribution's FFmpeg version to repeat all
observed default-selection choices.

```sh
python -B -m unittest test_av_source_receipt -v
python -B av_source_replay.py
```
