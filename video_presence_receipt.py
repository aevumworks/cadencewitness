"""Check actual non-cover video track presence and bounded decoded frame minimum."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys


def run(*args):
    return subprocess.check_output(args, timeout=30)


def streams(path, selector):
    data = run("ffprobe", "-v", "error", "-protocol_whitelist", "file",
               "-select_streams", selector, "-show_entries",
               "stream=index,width,height:stream_disposition=attached_pic",
               "-of", "json", str(path.resolve()))
    rows = json.loads(data)["streams"]
    if len(rows) > 16 or len({row["index"] for row in rows}) != len(rows):
        raise ValueError("bounded distinct video streams required")
    for row in rows:
        if (type(row["index"]) is not int or row["index"] < 0
                or type(row["width"]) is not int or not 1 <= row["width"] <= 4096
                or type(row["height"]) is not int or not 1 <= row["height"] <= 2160
                or row["disposition"]["attached_pic"] not in (0, 1)):
            raise ValueError("unsupported video declaration")
    return rows


def sample(path, stream_index, minimum):
    raw = run("ffmpeg", "-v", "error", "-xerror", "-protocol_whitelist", "file",
              "-noautorotate", "-i", str(path.resolve()), "-map", f"0:{stream_index}",
              "-an", "-sn", "-dn", "-frames:v", str(minimum), "-fps_mode", "passthrough",
              "-c:v", "rawvideo", "-pix_fmt", "rgb24", "-f", "framehash", "-hash", "sha256", "-")
    frames = []
    for line in raw.decode("ascii").splitlines():
        if not line or line.startswith("#"):
            continue
        fields = [x.strip() for x in line.split(",")]
        if len(fields) != 6 or fields[0] != "0" or not re.fullmatch("[a-f0-9]{64}", fields[5]):
            raise ValueError("unrecognized frame receipt")
        frames.append(fields[5])
    if len(frames) > minimum:
        raise ValueError("frame sample budget")
    return len(frames)


def review(path, expected, minimum, attached=None):
    path = Path(path)
    if (not path.is_file() or not 0 < path.stat().st_size <= 128 * 1024 * 1024
            or not 0 <= expected <= 16 or not 1 <= minimum <= 120
            or (attached is not None and not 0 <= attached <= 16)):
        raise ValueError("bounded trusted local file and contract required")
    before = path.stat()
    all_video, ordinary = streams(path, "v"), streams(path, "V")
    a = {r["index"]: r for r in all_video}
    b = {r["index"]: r for r in ordinary}
    if not b.keys() <= a.keys() or any(r != a[i] or r["disposition"]["attached_pic"]
                                       for i, r in b.items()):
        raise ValueError("inconsistent stream probe")
    covers = sum(r["disposition"]["attached_pic"] for r in all_video)
    counts = [sample(path, i, minimum) for i in b]
    after = path.stat()
    if (before.st_size, before.st_mtime_ns, before.st_ino) != (after.st_size, after.st_mtime_ns, after.st_ino):
        raise ValueError("file changed during review")
    matches = (len(b) == expected and (attached is None or covers == attached)
               and all(n >= minimum for n in counts))
    return {"matches": matches, "video_streams_v": len(a), "ordinary_video_streams_V": len(b),
            "attached_pictures": covers, "required_minimum_frames": minimum,
            "sampled_frame_counts": counts,
            "ordinary_stream_count_matches": len(b) == expected,
            "attached_picture_count_matches": None if attached is None else covers == attached}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument("--expected-video-tracks", type=int, required=True)
    p.add_argument("--min-frames", type=int, required=True)
    p.add_argument("--expected-attached-pictures", type=int)
    a = p.parse_args()
    try:
        r = review(a.file, a.expected_video_tracks, a.min_frames, a.expected_attached_pictures)
    except (ValueError, OSError, TypeError, KeyError, subprocess.SubprocessError):
        print("unavailable: unsupported or unreadable media", file=sys.stderr)
        return 2
    print(json.dumps(r, sort_keys=True))
    return 0 if r["matches"] else 1


if __name__ == "__main__":
    sys.exit(main())
