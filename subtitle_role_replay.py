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

