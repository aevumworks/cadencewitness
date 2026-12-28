# MP4 clean aperture is independent of coded samples

Real FFmpeg 7.1.6 encoded a silent original two-frame 96×64 test pattern.
The experiment adds one clean-aperture (clap) atom to the same AVC visual
sample entry in a nonfragmented MP4 whose movie metadata follows media
data; no encoded sample or sample offset changes.

| Declaration | Packet hashes and PTS | Uncropped RGB bytes | Cropped RGB equal reference |
|---|---|---|---|
| absent | identical | identical | yes |
| explicit 96×64 | identical | identical | yes |
| 80×48, centered | identical | identical | no |
| 80×48, fractional offsets | identical | identical | no |

Container cropping produces 23,040 RGB bytes versus 36,864 uncropped.
FFmpeg with -apply_cropping 0 retains identical original decoded samples.
These are observed decoder options, not a guarantee of every player.
The invalid zero denominator is refused.

```sh
python -S -B clean_aperture_receipt.py approved.mp4 > aperture.json
# Retain the independently approved SHA-256 of aperture.json.
python -S -B clean_aperture_receipt.py received.mp4 --contract aperture.json --require-contract-sha256 APPROVED_PIN
```

The reader inspects the bounded movie box and exact rationals in a
single ordinary AVC/HEVC visual entry. It distinguishes absent from full
explicit aperture, retains signed fractional offsets, refuses duplicate
and invalid declarations. It does not certify playback, bitstream crops,
render geometry, multiple entries/tracks, or encrypted/fragmented files.
Use settled trusted MP4s. Exit 0 match/capture, 1 declared difference,
2 unavailable. No input modified.

[Actual fixture replay](clean_aperture_replay.py) · [Observed results](clean-aperture-observed.json).
```sh
python -S -B -m unittest test_clean_aperture_receipt
python -B clean_aperture_replay.py
```
