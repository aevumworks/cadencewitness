# Check raw subtitle timeline before muxing

A successful demux is not proof of a valid original cue timeline.
This dependency-free, read-only check covers simple UTF-8 SRT and WebVTT
without settings or metadata blocks. It reports backwards and zero-duration
cue ordinals, regressed start order, and overlap with prior positive cues
separately. Overlap is diagnostic, not itself a failure. Exit 0 means
positive durations and ordered starts; 1 means the checked rule fails;
2 means unavailable/unsupported input. This is not a complete subtitle
conformance or audio alignment checker.

```sh
python -S -B subtitle_timeline_receipt.py captions.vtt
python -S -B -m unittest test_subtitle_timeline_receipt
```

Native local Whisper writer calibration: exact source Git blob
`79658fc751882c54fd1fe0dc015281ee19cdbecb` of
[whisper/utils.py](https://github.com/openai/whisper/blob/86098128c0b4f24f0e2aa2994de830614b474227/whisper/utils.py).
Six invented word-timestamp families, two actual writers (SRT and VTT),
both ordinary and highlighted output: 24 cases. Six highlighted outputs
failed the raw timeline rule; six backwards intervals and two zero
duration intervals across both formats. All 24 ffprobe 7.1.6 calls
returned zero with the same number of packets as raw cues, so success
and count alone did not establish valid timing. Non-highlighted controls
passed. Overlapping word timings and sub-millisecond durations are
synthetic inputs; no claim about real Whisper model frequency.

Replay with the exact trusted local source file, no model or audio:

```sh
python -B subtitle_whisper_timeline_replay.py /path/to/whisper/utils.py
```

[Recorded results](whisper-timeline-observed.json). The replay uses only
invented text and timestamps. No upstream source is included, no upstream
patch is proposed. Inspect original cue coordinates before interpreting
packet order; no automatic retiming is performed.

Hosted native CI pins the source revision, requires all 24 ffprobe observations,
and checks the original cue coordinates and timeline classifications exactly.
Demux exit status and packet count are retained as version-dependent observations.
