# A missing rotation property is not always a wrong decoded frame

[MoviePy #2631](https://github.com/Zulko/moviepy/issues/2631) reports
a zero rotation property when newer FFmpeg spells its display-matrix
metadata differently. We built 24 original silent diagnostic clips
per route (three frame shapes, four rotations, with/without vertical
reflection). Every clip has four lossless, asymmetrically colored RGB
frames; no existing footage or audio is used. The actual MoviePy
2.2.1 installed distribution and exact source revision
`211e4b15f6ce4f34a6a9efbfff40590e43a68f77` were read with FFmpeg 7.1.6
and the bundled FFmpeg 9.0.2. An independent decode with the same binary,
plus ffprobe's declared rotation, was compared with MoviePy's first
visible RGB frame.

| Route (24 each) | Rotation presence matches | Expected frame shape | Exact displayed RGB |
|---|---:|---:|---:|
| Release with FFmpeg 7 | 24 | 24 | 24 |
| Source with FFmpeg 7 | 24 | 24 | 24 |
| Release with FFmpeg 9 | 6 | 16 | 16 |
| Source with FFmpeg 9 | 6 | 16 | 16 |
| Release FFmpeg 9, explicit approved display size | 6 | 24 | 24 |

"Rotation presence" checks whether the scalar is zero versus nonzero;
it does not assert a universal sign convention or capture reflection.
With FFmpeg 9, all 18 nonzero declarations report zero in MoviePy.
The 180-degree and square-frame controls still return exact displayed
RGB despite the metadata discrepancy. Eight non-square quarter-turn
cases have incorrect frame shape and bytes due to automatic size
selection. An explicit independently approved display size recovers
the selected decoded pixels on all 24 release controls, but does
not repair the rotation-property reporting. This is a fixture-specific
display control, not a general player fix or a change to MoviePy.

## Reproduce

```sh
python -m pip install moviepy==2.2.1 numpy==2.3.5 imageio-ffmpeg==0.8.2
ROTATION_FFMPEG=bundled python -B moviepy_rotation_replay.py
ROTATION_FFMPEG=bundled ROTATION_CONTROL=1 python -B moviepy_rotation_replay.py
```

The replay also requires a local ffprobe; it uses temporary directories
and no remote footage. Use the existing read-only
`timeline_receipt.py approved.mp4 delivered.mp4 --require-display-matrix`
for independent declared-matrix and decoded-frame comparisons of settled
files. That receipt does not assert how a specific editor interprets
the declaration. Native CI compares the bundled route and explicit-size
control; reports for the system FFmpeg 7 route record the local experiment.
