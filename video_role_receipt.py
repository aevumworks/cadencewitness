"""Verify selected FFmpeg video-track identity and default declaration on short FFV1 files."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

MAX_BYTES = 128 * 1024 * 1024
MAX_FRAMES = 120


def run(*args):
    return subprocess.check_output(args, timeout=30)


def probe(path):
    if not path.is_file() or not 0 < path.stat().st_size <= MAX_BYTES:
        raise ValueError("small trusted local file required")
    rows = json.loads(run("ffprobe", "-v", "error", "-protocol_whitelist", "file",
                          "-select_streams", "v", "-show_entries",
                          "stream=codec_name,width,height:stream_disposition=default,attached_pic",
                          "-of", "json", str(path.resolve())))["streams"]
    if not 1 <= len(rows) <= 8:
        raise ValueError("bounded video roster required")
    for row in rows:
        if (row["codec_name"] != "ffv1" or not 1 <= row["width"] <= 512
                or not 1 <= row["height"] <= 512
                or row["disposition"]["attached_pic"] != 0
                or row["disposition"]["default"] not in (0, 1)):
            raise ValueError("short ordinary FFV1 video tracks only")
    return rows


def frame_identity(path, ordinal=None):
    mapping = [] if ordinal is None else ["-map", f"0:v:{ordinal}"]
    data = run("ffmpeg", "-v", "error", "-xerror", "-protocol_whitelist", "file",
               "-noautorotate", "-i", str(path.resolve()), *mapping,
               "-an", "-sn", "-dn", "-frames:v", str(MAX_FRAMES + 1),
               "-fps_mode", "passthrough", "-c:v", "rawvideo", "-pix_fmt", "rgb24",
               "-f", "framehash", "-hash", "sha256", "-").decode("ascii")
    sizes = re.findall(r"(?m)^#dimensions 0: (\d+)x(\d+)\s*$", data)
    if len(sizes) != 1:
        raise ValueError("missing video dimensions")
    width, height = map(int, sizes[0])
    if not 1 <= width <= 512 or not 1 <= height <= 512:
        raise ValueError("decoded dimension budget")
    rows = []
    for line in data.splitlines():
        if not line or line.startswith("#"):
            continue
        fields = [p.strip() for p in line.split(",")]
        if (len(fields) != 6 or fields[0] != "0"
                or int(fields[4]) != width * height * 3
                or not re.fullmatch(r"[0-9a-f]{64}", fields[5])):
            raise ValueError("unrecognized framehash record")
        rows.append(fields[5])
    if not 1 <= len(rows) <= MAX_FRAMES:
        raise ValueError("incomplete or over-limit decoded frame roster")
    return width, height, tuple(rows)


def read(path):
    rows = probe(path)
    tracks = [(frame_identity(path, i), row["disposition"]["default"])
              for i, row in enumerate(rows)]
    if any(tuple(t[0][:2]) != (r["width"], r["height"]) for t, r in zip(tracks, rows)):
        raise ValueError("decoded dimensions do not match stream declarations")
    return tracks, frame_identity(path)


def review(reference, candidate, primary):
    a, auto_a = read(reference)
    if (not 0 <= primary < len(a) or len({t[0] for t in a}) != len(a)
            or sum(t[1] for t in a) != 1 or a[primary] != (auto_a, 1)):
        raise ValueError("independently approved unique default and auto-selected primary required")
    b, auto_b = read(candidate)
    matches = [[j for j, t in enumerate(b) if t[0] == ref[0]] for ref in a]
    missing = [i for i, ms in enumerate(matches) if not ms]
    ambiguous = [i for i, ms in enumerate(matches) if len(ms) > 1]
    extra = sorted(set(range(len(b))) - {j for ms in matches for j in ms})
    changed = [i for i, ms in enumerate(matches) if len(ms) == 1 and a[i][1] != b[ms[0]][1]]
    selected = [i for i, t in enumerate(a) if t[0] == auto_b]
    status = ("unverified" if ambiguous else "differs" if
              missing or extra or changed or selected != [primary] else "matches")
    return {"status": status, "candidate_ordinals": matches,
            "missing_approved_tracks": missing, "unexpected_candidate_tracks": extra,
            "ambiguous_approved_tracks": ambiguous, "default_changed_tracks": changed,
            "actual_ffmpeg_auto_selected_approved_identity": selected}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved", type=Path)
    p.add_argument("candidate", type=Path)
    p.add_argument("--primary", type=int, required=True)
    a = p.parse_args()
    try:
        result = review(a.approved, a.candidate, a.primary)
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        print("video role evidence unavailable", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return {"matches": 0, "differs": 1, "unverified": 2}[result["status"]]


if __name__ == "__main__":
    sys.exit(main())
