"""Compare independently approved short lossless audio tracks and declared roles."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

MAX_TRACKS = 16
MAX_BYTES = 128 * 1024 * 1024
MAX_SECONDS = 60


def probe(path):
    path = path.resolve()
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ValueError("expected a small trusted local file")
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file",
        "-select_streams", "a", "-show_entries",
        "stream=codec_name,sample_fmt,bits_per_raw_sample,sample_rate,channels,channel_layout:stream_tags=language:stream_disposition=default",
        "-of", "json", str(path)], timeout=30)
    streams = json.loads(raw)["streams"]
    if not isinstance(streams, list) or len(streams) > MAX_TRACKS:
        raise ValueError("unsupported audio track count")
    return streams


def identity(path, ordinal, stream):
    channels = stream["channels"]
    layout = stream["channel_layout"]
    rate = int(stream["sample_rate"])
    if (stream["codec_name"] != "flac" or stream["sample_fmt"] != "s16"
            or stream["bits_per_raw_sample"] != "16"
            or (channels, layout) not in ((1, "mono"), (2, "stereo"))
            or not 1 <= rate <= 96000):
        raise ValueError("expected 16-bit mono or stereo FLAC")
    # Emit at most one sample frame beyond the supported bound. If that
    # frame exists, reject; never accept a truncated matching prefix.
    limit = rate * MAX_SECONDS
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-xerror", "-protocol_whitelist", "file",
        "-i", str(path.resolve()), "-map", f"0:a:{ordinal}",
        "-af", f"atrim=end_sample={limit + 1}",
        "-c:a", "pcm_s16le", "-f", "s16le", "-"], timeout=30)
    stride = channels * 2
    if not raw or len(raw) % stride or len(raw) > limit * stride:
        raise ValueError("empty, invalid or over-limit decoded sample count")
    return (rate, layout, len(raw) // stride, hashlib.sha256(raw).hexdigest())


def read_contract(path):
    with path.open(encoding="utf-8") as f:
        raw = f.read(65537)
    if len(raw) > 65536:
        raise ValueError("contract too large")
    rows = json.loads(raw)
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_TRACKS:
        raise ValueError("expected 1 to 16 approved tracks")
    result = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"audio", "language", "default"}:
            raise ValueError("invalid fields")
        if (not isinstance(row["audio"], str) or not row["audio"]
                or not isinstance(row["language"], str) or not row["language"]
                or type(row["default"]) is not bool):
            raise ValueError("invalid values")
        source = path.parent / row["audio"]
        streams = probe(source)
        if len(streams) != 1:
            raise ValueError("reference must have exactly one audio track")
        result.append((identity(source, 0, streams[0]), row["language"], row["default"]))
    if len({row[0] for row in result}) != len(result):
        raise ValueError("approved audio identities must be unique")
    if sum(row[2] for row in result) != 1:
        raise ValueError("declare exactly one approved default track")
    return result


def read_candidate(path):
    result = []
    for i, stream in enumerate(probe(path)):
        default = stream["disposition"]["default"]
        if type(default) is not int or default not in (0, 1):
            raise ValueError("invalid default disposition")
        result.append((identity(path, i, stream),
                       stream.get("tags", {}).get("language"), bool(default)))
    return result


def receipt(approved, actual):
    matches = [[j for j, current in enumerate(actual) if ref[0] == current[0]]
               for ref in approved]
    ambiguous = [i for i, ms in enumerate(matches) if len(ms) > 1]
    missing = [i for i, ms in enumerate(matches) if not ms]
    extra = sorted(set(range(len(actual))) - {j for ms in matches for j in ms})
    changes = []
    for i, ms in enumerate(matches):
        if len(ms) == 1:
            j = ms[0]
            fields = [name for n, name in enumerate(("language", "default"), 1)
                      if approved[i][n] != actual[j][n]]
            if fields:
                changes.append({"approved_track": i, "candidate_track": j, "fields": fields})
    status = ("unverified" if ambiguous else
              "differs" if missing or extra or changes else "matches")
    return {"status": status, "matching_candidate_ordinals": matches,
            "missing_approved_tracks": missing, "unexpected_candidate_tracks": extra,
            "ambiguous_approved_tracks": ambiguous, "metadata_changes": changes}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args(argv)
    try:
        report = receipt(read_contract(args.contract), read_candidate(args.candidate))
    except (OSError, ValueError, TypeError, AttributeError, KeyError, subprocess.SubprocessError):
        parser.exit(2, "unable to verify audio role contract\n")
    print(json.dumps(report, indent=2))
    return {"matches": 0, "differs": 1, "unverified": 2}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
