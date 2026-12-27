# Subtitle delivery: packet identity versus declared track role

A silent, synthetic Matroska replay with FFmpeg/ffprobe 7.1.6. Both intended subtitle tracks can be present with exactly approved cue text bytes and timings while the package declares the wrong language, default, or forced flag.

The existing [subtitle receipt](SUBTITLE-RECEIPT.md) checks a caller-selected SubRip packet sequence. This research example binds two distinct approved SRTs by that same receipt, then checks separately approved metadata for their unique matching tracks. Reordering does not alone constitute a failure.

## Observed output

| Actual muxed candidate | Decoded video frame/timing receipt | Both cue identities | Declared role receipt |
|---|---|---|---|
| baseline | equal | match | match |
| tracks reordered | equal | match | match |
| default flags flipped | equal | match | differs, two flags |
| language tags swapped | equal | match | differs, two tags |
| forced flag added | equal | match | differs, one flag |
| duplicate subtitle content | equal | not uniquely verified | unverified |

All six variants use the same 30-frame, three-second video. The script checks FFmpeg framemd5 output for decoded video, actual subtitle packet hashes and exact rational timestamps through the existing receipt, and separately probed tags and dispositions. Two runs produced byte-identical result lines. The example is deliberately limited to two distinct short SubRip inputs, not a general-purpose production matcher.

The declared default and forced flags are **hints, not a guarantee of player behavior**; see [Matroska RFC 9559 section 19](https://www.rfc-editor.org/rfc/rfc9559.html#section-19) and [FFmpeg Matroska muxer](https://ffmpeg.org/ffmpeg-formats.html#matroska). The approved language labels are supplied externally; the example does not infer language from text. No actual customer material, sound, translated media, or playback validation is involved.

### The legacy language label is a narrower contract

[Explicit Chinese script declaration replay](SUBTITLE-SCRIPT-REPLAY.md):
two Matroska subtitle tracks retain identical legacy `chi` labels,
approved cue identities and role flags while the preferred BCP 47
declarations are reversed. The existing ffprobe role receipt is
correctly scoped to the metadata it actually sees; it is not a proof
of a script-specific delivery contract. A separate native MKVToolNix
demonstration verifies declarations by extracting each track's cue identity.

## Reproduce

Save the script below beside `subtitle_receipt.py` and `ffprobe_timestamps.py` from this repository, then run `python subtitle_role_replay.py` with FFmpeg and ffprobe on PATH. All newly created media are temporary.

```python
"""Offline bilingual subtitle metadata replay; invented text, silent video."""
import json
from pathlib import Path
import subprocess
import tempfile

from subtitle_receipt import compare, read_subtitles


def run(*args):
    return subprocess.check_output(args, text=True, encoding="utf-8")


def probe(path):
    return json.loads(run(
        "ffprobe", "-v", "error", "-select_streams", "s",
        "-show_entries", "stream=index:stream_tags=language:stream_disposition=default,forced",
        "-of", "json", str(path)))["streams"]


def frames(path):
    return run("ffmpeg", "-v", "error", "-i", str(path),
               "-map", "0:v:0", "-f", "framemd5", "-")


def mux(video, source, out, order, labels, defaults, forced):
    args = ["ffmpeg", "-v", "error", "-i", str(video)]
    for i in order:
        args += ["-i", str(source[i])]
    args += ["-map", "0:v:0", "-map", "1:s:0", "-map", "2:s:0",
             "-c", "copy", "-default_mode", "passthrough"]
    for j in range(2):
        disp = "+".join(name for name, active in
                        (("default", defaults[j]), ("forced", forced[j])) if active) or "0"
        args += [f"-metadata:s:s:{j}", f"language={labels[j]}",
                 f"-disposition:s:{j}", disp]
    run(*args, str(out))


def receipt(approved, expected, out):
    streams = probe(out)
    actual = [read_subtitles(out, i) for i in range(len(streams))]
    matches = [[i for i, value in enumerate(actual)
                if compare(ref, value)["matched"]] for ref in approved]
    if any(len(m) != 1 for m in matches) or len(set(m[0] for m in matches)) != len(actual):
        return {"cue_identity": False, "role_receipt": "unverified"}
    differences = []
    for i, (j,) in enumerate(matches):
        s = streams[j]
        declared = (s.get("tags", {}).get("language"),
                    s["disposition"]["default"], s["disposition"]["forced"])
        for k, name in enumerate(("language", "default", "forced")):
            if declared[k] != expected[i][k]:
                differences.append(f"{i}:{name}")
    return {"cue_identity": True, "ordinals": [m[0] for m in matches],
            "role_receipt": "differs" if differences else "matches",
            "differences": differences}


def main():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        video = d / "video.mkv"
        run("ffmpeg", "-v", "error", "-f", "lavfi", "-i",
            "testsrc2=size=160x90:rate=10:duration=3", "-an", "-c:v", "ffv1", str(video))
        src = [d / "zh.srt", d / "en.srt"]
        for p, word in zip(src, ("开始", "Begin")):
            p.write_text(f"1\n00:00:00,200 --> 00:00:00,700\n{word}\n\n", encoding="utf-8")
        approved = [read_subtitles(p) for p in src]
        expected = [("zho", 1, 0), ("eng", 0, 0)]
        cases = [
            ("baseline", [0, 1], ["zho", "eng"], [1, 0], [0, 0], "matches"),
            ("reordered", [1, 0], ["eng", "zho"], [0, 1], [0, 0], "matches"),
            ("default_flipped", [0, 1], ["zho", "eng"], [0, 1], [0, 0], "differs"),
            ("language_swapped", [0, 1], ["eng", "zho"], [1, 0], [0, 0], "differs"),
            ("forced_added", [0, 1], ["zho", "eng"], [1, 0], [0, 1], "differs"),
            ("duplicate_content", [0, 0], ["zho", "eng"], [1, 0], [0, 0], "unverified"),
        ]
        baseline = frames(video)
        for name, order, labels, defaults, forced, wanted in cases:
            out = d / (name + ".mkv")
            mux(video, src, out, order, labels, defaults, forced)
            result = receipt(approved, expected, out)
            video_equal = frames(out) == baseline
            assert video_equal and result["role_receipt"] == wanted, (name, result)
            assert result["cue_identity"] == (wanted != "unverified"), (name, result)
            print(json.dumps({"case": name, "video_framemd5_equal": video_equal, **result},
                             ensure_ascii=False))


if __name__ == "__main__":
    main()
```

## Reusable local delivery command

The replay is now also checked in as `subtitle_role_replay.py`. For an actual local delivery, create an independently approved JSON contract beside the SRT references:

```json
[
  {"srt":"zh.srt","language":"zho","default":true,"forced":false},
  {"srt":"en.srt","language":"eng","default":false,"forced":false}
]
```

Run `python subtitle_role_receipt.py approved.json delivered.mkv`. Each approved track must have a distinct packet identity; all candidate subtitle streams must be SubRip. The checker supports 1–16 tracks, permits order changes, and reports missing/extra tracks, ambiguous matches and changed declared fields without printing subtitle text or hashes. Language tags are exact strings, not inferred or normalized. Exit 0 matches, 1 differs, 2 is ambiguous or cannot complete. It checks subtitle roles only, not video or player rendering.

The local integration test `python -m unittest test_subtitle_role_receipt -v` passed six real Matroska cases, no-subtitle delivery, and duplicate approval rejection using FFmpeg/ffprobe 7.1.6. Input and candidate bytes were unchanged. Other FFmpeg versions remain unverified by this run.
