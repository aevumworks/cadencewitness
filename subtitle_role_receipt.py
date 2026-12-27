"""Verify local SubRip track identities and separately approved track metadata."""
import argparse
import json
from pathlib import Path
import subprocess

from subtitle_receipt import read_subtitles


def read_contract(path, *, reject_duplicate_keys=False):
    with path.open(encoding="utf-8") as f:
        raw = f.read(65537)
    if len(raw) > 65536:
        raise ValueError("contract too large")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate contract member")
            result[key] = value
        return result
    rows = json.loads(raw, object_pairs_hook=unique if reject_duplicate_keys else None)
    if not isinstance(rows, list) or not 1 <= len(rows) <= 16:
        raise ValueError("expected 1 to 16 approved tracks")
    approved = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"srt", "language", "default", "forced"}:
            raise ValueError("invalid track contract fields")
        if (not isinstance(row["srt"], str) or not row["srt"]
                or not isinstance(row["language"], str) or not row["language"]
                or type(row["default"]) is not bool or type(row["forced"]) is not bool):
            raise ValueError("invalid track contract values")
        source = path.parent / row["srt"]
        if source.suffix.lower() != ".srt":
            raise ValueError("reference must be an SRT")
        approved.append((read_subtitles(source), row["language"], row["default"], row["forced"]))
    if len({tuple(row[0]) for row in approved}) != len(approved):
        raise ValueError("approved tracks lack unique packet identities")
    return approved


def read_candidate(path):
    if not path.is_file():
        raise ValueError("expected a local candidate file")
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file",
        "-select_streams", "s", "-show_entries",
        "stream=codec_name:stream_tags=language:stream_disposition=default,forced",
        "-of", "json", str(path.resolve())], text=True, encoding="utf-8")
    streams = json.loads(raw).get("streams", [])
    if not isinstance(streams, list) or len(streams) > 16:
        raise ValueError("unsupported subtitle count")
    result = []
    for i, s in enumerate(streams):
        if s.get("codec_name") != "subrip":
            raise ValueError("candidate contains non-SubRip subtitles")
        disp = s["disposition"]
        if any(type(disp[k]) is not int or disp[k] not in (0, 1) for k in ("default", "forced")):
            raise ValueError("invalid disposition")
        result.append((read_subtitles(path, i), s.get("tags", {}).get("language"),
                       bool(disp["default"]), bool(disp["forced"])))
    return result


def receipt(approved, actual):
    matches = [[j for j, value in enumerate(actual) if ref[0] == value[0]]
               for ref in approved]
    ambiguous = [i for i, m in enumerate(matches) if len(m) > 1]
    missing = [i for i, m in enumerate(matches) if not m]
    matched = {j for m in matches for j in m}
    extra = sorted(set(range(len(actual))) - matched)
    changes = []
    for i, m in enumerate(matches):
        if len(m) != 1:
            continue
        j = m[0]
        fields = [name for n, name in enumerate(("language", "default", "forced"), 1)
                  if approved[i][n] != actual[j][n]]
        if fields:
            changes.append({"approved_track": i, "candidate_track": j, "fields": fields})
    status = ("unverified" if ambiguous else
              "differs" if missing or extra or changes else "matches")
    return {"status": status, "matching_candidate_ordinals": matches,
            "missing_approved_tracks": missing, "unexpected_candidate_tracks": extra,
            "ambiguous_approved_tracks": ambiguous, "metadata_changes": changes}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("contract", type=Path)
    p.add_argument("candidate", type=Path)
    a = p.parse_args()
    try:
        report = receipt(read_contract(a.contract), read_candidate(a.candidate))
    except (OSError, ValueError, ZeroDivisionError, TypeError, AttributeError, KeyError, subprocess.CalledProcessError):
        p.error("unable to verify subtitle role contract")
    print(json.dumps(report, indent=2))
    return {"matches": 0, "differs": 1, "unverified": 2}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())

