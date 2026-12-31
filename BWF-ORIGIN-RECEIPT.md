# Declared Broadcast Wave origin is separate from PCM delivery

An audio file with the same decoded sample values may carry a different
timeline placement. The [EBU BWF specification, Tech 3285](https://tech.ebu.ch/publications/tech3285/)
defines a 64-bit sample reference in the bext chunk, measured relative
to midnight in samples at the declared rate. A missing chunk is not an
explicit reference of zero.

## Actual nonmusical calibration

FFmpeg 7.1.6 stream-copy wrote the same authored, mono 96 kHz PCM16
4,096-frame numeric calibration signal into five WAV controls. There
is no music or speech content. Each raw PCM block SHA-256 was identical,
`cd79c17fef22b4b9f7db63084091f47b0076dc8de223ef289f290828a8e1f6ba`.
Actual ffprobe independently reported the reference tags. Native
96 kHz output used the WAVE_FORMAT_EXTENSIBLE PCM subtype, not the
classic 16-byte fmt chunk.

| Control | Reference samples | Seconds relative to declared midnight |
| --- | ---: | ---: |
| Explicit zero | 0 | 0 |
| One-second offset | 96,000 | 1 |
| High-word control | 4,294,967,392 | 134217731/3000 |
| Strip metadata, still write bext | 0 | 0 |
| Omit bext | absent | unknown |

The high-word control demonstrates that reading only the lower
32 bits would be wrong. In this replay `-map_metadata -1 -write_bext 1`
on the high-word input emitted an explicit zero; `-write_bext 0`
omitted the field. Both outputs retained all PCM samples. This is
observed FFmpeg option behavior, not an allegation of a muxer bug
or evidence about any particular DAW's placement behavior.

## Try with your own pinned reference and candidate

```sh
python bwf_origin_review.py original.wav delivered.wav --require-approved-sha256 APPROVED_DIGEST
python -m unittest test_bwf_origin_review -v
```

For trusted local ordinary RIFF/WAVE mono/stereo PCM16 files up to
64 MiB, 8–192 kHz, the checker compares channel count, rate, complete
frame count and raw PCM payload hash, and separately reads both words
of the declared reference. Supported fmt layouts are ordinary PCM
and the exact PCM subtype of WAVE_FORMAT_EXTENSIBLE with 16 valid bits.
The channel mask is reported but **not** part of this limited PCM/origin
contract; this is not channel-layout validation. Exit 0 requires
identical PCM contract and present, equal sample references; differing
or unknown references return 1; malformed/unsupported data returns 2.
The optional approved digest pins the reference's exact bytes; an invalid
pin or unknown BEXT version is unavailable. Versions 0–2 are supported.
Even two missing references do not satisfy an explicit placement
contract. A reported seconds delta is meaningful only when a common
date and origin have independently been established.

No file changes, audio output, RF64/W64, loudness, dates, timecode-frame
interpretation, editing software integration or audible-quality
assessment. Compare a known approved source, not a newly reconstructed
reference. The optional native integration tests actual FFmpeg and
ffprobe using generated calibration inputs.

## Independent reader agreement

[OnsetWitness has a related explicit origin-and-PCM receipt](https://github.com/aevumworks/onsetwitness/tree/159d623a6a96f8f67236948a4368aca33562c4ae). It requires an approved byte pin and a present reference, while this CadenceWitness reader additionally reports the rational sample/time delta and treats an absent reference as unknown. They are overlapping acceptance scopes, not two separate inventions. Choose CadenceWitness for the delta report; use OnsetWitness when a mandatory approved-source pin and explicit reference are required.

Both independent implementations agreed across 12 synthetic same-rate
controls and deliberately distinct or unavailable cases (24 CLI calls):
explicit zero/high word, one-sample shift, absence, changed rate, unsupported
version and incomplete file. Run with the exact reviewed OnsetWitness source
checkout linked above:

```sh
python -S -B bwf_reader_agreement.py --onset-source ../onsetwitness
```
[Observed comparison](bwf-reader-agreement-observed.json). The overlapping
scope is independently verified; other supported format variations differ.
