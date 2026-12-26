"""Compare literal reported single-video MOV timecode evidence, not timestamp math."""
import argparse
import json
from pathlib import Path
import re
import subprocess

LABEL = re.compile(r"[0-9]{2}:[0-9]{2}:[0-9]{2}[:;][0-9]{2}")
RATE = re.compile(r"[1-9][0-9]*/[1-9][0-9]*")


def observation(data):
    streams = data.get("streams")
    if not isinstance(streams, list) or any(not isinstance(r, dict) for r in streams):
        raise ValueError("invalid stream inventory")
    videos = [r for r in streams if r.get("codec_type") == "video"]
    tracks = [r for r in streams if r.get("codec_tag_string") == "tmcd"]
    if len(videos) != 1:
        raise ValueError("requires exactly one reported video stream")
    def field(row, key, pattern, *, tag=False):
        values = row.get("tags") if tag else row
        raw = values.get(key) if isinstance(values, dict) else None
        return raw if isinstance(raw, str) and pattern.fullmatch(raw) else None
    video = videos[0]
    track = tracks[0] if len(tracks) == 1 else {}
    return {"video_timecode": field(video, "timecode", LABEL, tag=True),
            "video_reported_rate": field(video, "avg_frame_rate", RATE),
            "tmcd_count": len(tracks),
            "tmcd_timecode": field(track, "timecode", LABEL, tag=True),
            "tmcd_reported_rate": field(track, "avg_frame_rate", RATE)}


def read(path):
    path = Path(path).resolve()
    if not path.is_file():
        raise ValueError("expected local media file")
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,codec_tag_string,avg_frame_rate:stream_tags=timecode",
         "-of", "json", str(path)], capture_output=True, text=True,
        check=True, timeout=30)
    return observation(json.loads(result.stdout))


def compare(before, after):
    # Only a unique track plus all four reported values is sufficient reference
    # evidence. No association or timecode arithmetic is inferred.
    known_reference = before["tmcd_count"] == 1 and all(
        before[k] is not None for k in before if k != "tmcd_count")
    known_candidate = after["tmcd_count"] == 1 and all(
        after[k] is not None for k in after if k != "tmcd_count")
    differences = [key for key in before if before[key] != after[key]]
    if not known_reference or after["tmcd_count"] > 1:
        state = "unavailable"
    elif differences:
        state = "different"
    elif known_candidate:
        state = "same"
    else:
        state = "unavailable"
    return {"reference": before, "delivered": after, "differences": differences,
            "status": state}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference", type=Path)
    p.add_argument("delivered", type=Path)
    args = p.parse_args()
    try:
        result = compare(read(args.reference), read(args.delivered))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        p.exit(2, f"Cannot check reported timecode: {exc}\n")
    print(json.dumps(result, indent=2))
    return {"same": 0, "different": 1, "unavailable": 2}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
