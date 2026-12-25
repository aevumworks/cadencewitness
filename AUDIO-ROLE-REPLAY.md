# Both approved audio tracks can survive with the wrong default role

A lossless remux may preserve every decoded audio sample and still
select a different track by default. This controlled experiment uses
two one-second numerical test signals (not dialogue or music) as
stand-ins for two independently approved language tracks.

Run with FFmpeg and ffprobe installed:

```sh
python audio_role_replay.py
```

FFmpeg 7.1.6 produced the following results in two identical runs.
Each signal is mono, 48 kHz, 16-bit decoded PCM from FLAC. The script
matches exact decoded SHA-256 sample digests against the two distinct
approved signals, then compares language and default declarations.

| Remux | Approved identities | Declared roles | FFmpeg automatic audio selection |
| --- | --- | --- | --- |
| Unchanged | both, original order | match | original English-tagged signal |
| Reordered | both, reversed order | match | original English-tagged signal |
| Default flipped | both, original order | differ | original Japanese-tagged signal |
| Language flipped | both, original order | differ | original English-tagged signal |
| Duplicate | ambiguous/missing identity | unverified | ambiguous |

The default-flipped case preserves both decoded tracks in their
original order. Only the flags change. Nevertheless, FFmpeg's
automatic audio selection (no explicit audio map) switches from
the first approved signal to the other. This is a real tool selection
result, **not a guarantee of every player or platform's behavior**.
The language strings are fictional external labels, not inferred
languages. Reordering by itself need not change track roles.

This fixture is not a general-purpose audio-language matcher: it is
limited to two distinct lossless synthetic mono signals and compares
sample bytes, not timestamps, actual dialogue language, loudness or
perceptual quality. It creates only temporary files. See also the
[independent subtitle role receipt](SUBTITLE-ROLE-REPLAY.md) and
[stereo channel-order receipt](AUDIO-CHANNEL-REPLAY.md).

```sh
python -m unittest test_audio_role_replay -v
```

## Check a trusted lossless delivery

Create a small JSON contract with one independently approved, distinct
single-audio-track reference per intended role. Example:

```json
[
  {"audio":"english.flac","language":"eng","default":true},
  {"audio":"japanese.flac","language":"jpn","default":false}
]
```

Then run:

```sh
python audio_role_receipt.py approved.json delivered.mkv
```

The checker matches decoded PCM identity independent of audio stream order
(sample rate, mono/stereo layout, exact sample count and ordered 16-bit
sample digest), then compares the approved exact language tag and default
disposition. Declare exactly one intended default. It reports only track
ordinals and changed metadata field names, not sample bytes or hashes.
Exit 0 matches, 1 differs, 2 is ambiguous or unavailable.

Supported inputs are trusted local files of at most 128 MiB, with 1–16
approved distinct 16-bit mono/stereo FLAC tracks, up to 96 kHz and 60
seconds per track. Files with more than the sample limit are rejected,
not accepted on a matching prefix. Candidate non-FLAC audio is unsupported;
a candidate with no audio differs. The command does not resample, downmix,
infer spoken language, select audio itself, or inspect packet timestamps,
delays, exact seek behavior, all disposition flags or any particular player.
No input is modified. This is a decoded-sample and declared-role check.

```sh
python -m unittest test_audio_role_receipt test_audio_role_replay -v
```
