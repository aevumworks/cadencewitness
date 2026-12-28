"""Native synthetic cover-only, audio-only, still and ordinary video acceptance."""
import json
from pathlib import Path
import subprocess
import tempfile
import sys

from video_presence_receipt import run


def main():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        cover = root / "cover.jpg"
        run("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:s=96x64",
            "-frames:v", "1", "-c:v", "mjpeg", str(cover))
        silent = ("-f", "lavfi", "-i", "anullsrc=r=8000:cl=mono:d=1")
        video = ("-f", "lavfi", "-i", "color=blue:s=96x64:r=6:d=1")
        files = {name: root / (name + ".mp4") for name in
                 ("cover_only", "audio_only", "ordinary_static_frames", "one_frame", "video_with_cover")}
        run("ffmpeg", "-v", "error", *silent, "-i", str(cover),
            "-map", "0:a", "-map", "1:v", "-c:a", "aac", "-c:v", "copy",
            "-disposition:v:0", "attached_pic", str(files["cover_only"]))
        run("ffmpeg", "-v", "error", *silent, "-c:a", "aac", str(files["audio_only"]))
        run("ffmpeg", "-v", "error", *video, "-c:v", "mpeg4", str(files["ordinary_static_frames"]))
        run("ffmpeg", "-v", "error", *video, "-frames:v", "1", "-c:v", "mpeg4", str(files["one_frame"]))
        run("ffmpeg", "-v", "error", *video, "-i", str(cover), "-map", "0:v", "-map", "1:v",
            "-c:v:0", "mpeg4", "-c:v:1", "copy", "-disposition:v:1", "attached_pic",
            str(files["video_with_cover"]))
        cases = [
            ("cover_only", 1, 1, 0, [], 1),
            ("audio_only", 1, 0, 0, [], 1),
            ("ordinary_static_frames", 0, 1, 1, [2], 0),
            ("one_frame", 0, 1, 1, [1], 1),
            ("video_with_cover", 1, 2, 1, [2], 0),
            ("video_with_cover", 0, 2, 1, [2], 1),
        ]
        output = []
        for name, approved_covers, v, V, frames, code in cases:
            source = files[name]
            before = source.read_bytes()
            p = subprocess.run([sys.executable, "-S", "-B",
                                str(Path(__file__).with_name("video_presence_receipt.py")),
                                str(source), "--expected-video-tracks", "1", "--min-frames", "2",
                                "--expected-attached-pictures", str(approved_covers)],
                               capture_output=True, timeout=90)
            report = json.loads(p.stdout)
            if (p.returncode != code or report["video_streams_v"] != v
                    or report["ordinary_video_streams_V"] != V or report["sampled_frame_counts"] != frames
                    or source.read_bytes() != before):
                raise RuntimeError("unexpected native frame/cover verdict")
            output.append({"case": name, "approved_cover_count": approved_covers,
                           "exit": p.returncode, **report})
        print(json.dumps({"cases": output, "source_unchanged": True}, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
