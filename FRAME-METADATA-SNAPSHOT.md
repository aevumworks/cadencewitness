# Own editable frame pixels before metadata queries

[Pillow #11213](https://github.com/python-pillow/Pillow/issues/11213)
reports that the first frame-count query can discard edits on a lazy
animation decoder. This independent local image-delivery experiment
uses invented opaque RGB frames, not user content or a live service.

Across two released versions (11.3.0 and 13.0.0), each 36-case study
uses three formats (TIFF, GIF, APNG), three frame counts (2, 3, 5),
first/last frame selection and two metadata properties. Nine edited
raster losses per version occurred on the first frame: three TIFF
`n_frames`, three GIF `n_frames`, three GIF `is_animated`. The metadata
values and selected frame numbers were nevertheless correct. The
remaining 27 cases per version retained the intended pixels.

The optional `snapshot_rgb` helper reads metadata first and isolates
an editable RGB frame from its decoder. In all 72 experiments, the
edited detached raster survived source re-opening and independently
reopening a newly encoded PNG; source contents were unchanged.

```python
from pathlib import Path
from frame_metadata_snapshot import snapshot_rgb

snap = snapshot_rgb(Path('animation.gif').read_bytes(), 0)
snap.image.paste((210, 80, 40), (0, 0, 2, 2))
print(snap.frame_count, snap.frame_index)
# Use the owned raster for further editing/preview.
```

Requires Pillow. Limited to ordinary opaque 8-bit RGB conversions;
no transparency, animation timing, color management, original palette,
metadata preservation, higher-bit depth or hostile-input claim. This
returns a frame, not an edited animation or overwritten source.

```sh
python -B frame_metadata_replay.py
```

Checked captures: [11.3.0](frame-metadata-1130-observed.json),
[13.0.0](frame-metadata-1300-observed.json).
