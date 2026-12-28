# Distinguish HDR10 metadata values from their delivery location

[Apple's HLS authoring recommendations §§1.8 and 1.35](https://developer.apple.com/documentation/http-live-streaming/hls-authoring-specification-for-apple-devices)
address storage of Mastering Display Color Volume and Content Light Level
Information SEI messages in the HEVC configuration, not individual
samples. This is distinct from the hvc1 parameter-set policy, and
from matching the reported per-frame HDR values.

In a native silent FFmpeg/libx265 experiment we encoded four fictional
64×64 frames, then made two stream-copy variants. First we removed
in-band VPS/SPS/PPS, preserving the HDR SEI duplicates. Then we
removed sample SEI NALs while retaining the configuration. Both meet
the previous hvc1 parameter placement check, and have **identical
configuration bytes, 49,152 decoded YUV bytes, exact presentation times,
and reported mastering and content-light values**.

| Variant | Config 137/144 | Sample 137/144 | Placement result |
|---|---|---|---|
| Native duplicate | 1/1 | 1/1 | fail |
| Native config only | 1/1 | 0/0 | match |
| Native metadata omitted | 0/0 | 0/0 | fail |

The native master-display-only option also emitted a content-light
message in this specific encoder version, despite zero frames having
known positive content-light values. Thus message placement alone is
not a value-validity guarantee. Other encoders may differ.

```sh
python -B hdr_sei_placement.py received.mp4
```

The read-only diagnostic checks actual selected SEI payload types 137
and 144, not just NAL types 39/40. It removes emulation-prevention bytes,
parses extended payload headers and requires known static message sizes.
Other SEI messages do not count as these selected messages. It verifies
sample byte ranges against FFprobe packet SHA-256 values and parses
configuration data, within the existing standalone MP4 limits.
Exit 0 matches the narrow location predicate (both selected messages
present in configuration, neither in samples); 1 fails it; 2 means
unavailable. It does not assert HDR semantics, metadata accuracy,
fragmented MP4/HLS compliance or any device playback result.
The synthetic clip filters are experiment controls, not instructions
to strip real delivery metadata. No actual user footage is touched.

```sh
python -B -m unittest test_hdr_sei_placement -v
python -B hdr_sei_placement_replay.py
```

[Native report](hdr-sei-placement-observed.json) records the FFmpeg version
and all four cases. Structural controls also include unrelated sample
SEI, missing one selected message, malformed headers and extended lengths.
