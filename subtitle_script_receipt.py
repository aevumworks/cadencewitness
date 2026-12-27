"""Read-only Chinese script declaration receipt for trusted local Matroska SubRip tracks."""

import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from subtitle_receipt import read_subtitles
from subtitle_role_receipt import read_candidate, read_contract, receipt


SCRIPT_LABELS = {"zh-Hans", "zh-Hant"}


def bind_metadata(actual, extracted):
    """Map native track metadata to independently matched FFprobe packet identities."""
    if not 1 <= len(actual) <= 16 or len(actual) != len(extracted):
        raise ValueError("subtitle track inventory differs between native observations")
    mapped = [None] * len(actual)
    for packets, label, default, forced in extracted:
        matches = [i for i, x in enumerate(actual) if x[0] == packets]
        if len(matches) != 1 or mapped[matches[0]] is not None:
            raise ValueError("extracted cue identities are ambiguous or differ")
        i = matches[0]
        if (default, forced) != actual[i][2:]:
            raise ValueError("track flags disagree between native observations")
        if label is not None and (not isinstance(label, str) or not label or len(label) > 128):
            raise ValueError("invalid observed BCP 47 declaration")
        mapped[i] = (packets, label, default, forced)
    if any(x is None for x in mapped):
        raise ValueError("incomplete native identity mapping")
    return mapped


def review(approved, actual, extracted):
    if any(row[1] not in SCRIPT_LABELS for row in approved):
        raise ValueError("contract must declare explicit zh-Hans or zh-Hant")
    mapped = bind_metadata(actual, extracted)
    result = receipt(approved, mapped)
    unavailable = [i for i, candidates in enumerate(result["matching_candidate_ordinals"])
                   if len(candidates) == 1 and mapped[candidates[0]][1] not in SCRIPT_LABELS]
    if unavailable:
        result["status"] = "unverified"
        # Absence of evidence is not a confirmed differing language.
        for change in result["metadata_changes"]:
            if change["approved_track"] in unavailable:
                change["fields"] = [x for x in change["fields"] if x != "language"]
        result["metadata_changes"] = [x for x in result["metadata_changes"] if x["fields"]]
    result["unverified_script_declarations"] = unavailable
    result["declarations_by_candidate_ordinal"] = [x[1] for x in mapped]
    result["legacy_ffprobe_labels_by_candidate_ordinal"] = [x[1] for x in actual]
    return result


def read_extracted(candidate, mkvmerge, mkvextract):
    if not candidate.is_file() or candidate.suffix.lower() != ".mkv":
        raise ValueError("expected a local Matroska .mkv file")
    path = str(candidate.resolve())
    raw = subprocess.check_output([mkvmerge, "-J", path], timeout=30, encoding="utf-8")
    identified = json.loads(raw)
    container = identified.get("container", {})
    if container.get("type") != "Matroska" or container.get("recognized") is not True:
        raise ValueError("expected a recognized Matroska container")
    tracks = [track for track in identified["tracks"] if track.get("type") == "subtitles"]
    if not 1 <= len(tracks) <= 16:
        raise ValueError("expected 1 to 16 subtitle tracks")
    result, seen = [], set()
    with TemporaryDirectory(prefix="subtitle-script-receipt-") as tmp:
        folder = Path(tmp)
        for track in tracks:
            track_id = track["id"]
            prop = track["properties"]
            if (type(track_id) is not int or track_id < 0 or track_id in seen
                    or prop.get("codec_id") != "S_TEXT/UTF8"
                    or any(type(prop.get(k)) is not bool for k in ("default_track", "forced_track"))):
                raise ValueError("unsupported or ambiguous SubRip track declaration")
            seen.add(track_id)
            extracted = folder / f"track-{track_id}.srt"
            subprocess.run([mkvextract, path, "tracks", f"{track_id}:{extracted}"],
                           check=True, timeout=30, capture_output=True)
            result.append((read_subtitles(extracted), prop.get("language_ietf"),
                           prop["default_track"], prop["forced_track"]))
    return result


def review_file(contract, candidate, mkvmerge="mkvmerge", mkvextract="mkvextract"):
    """Read one explicitly specified contract/candidate; do not write a delivery."""
    try:
        # The native-tool evidence is deliberately required, rather than
        # pretending a legacy ffprobe projection establishes script.
        approved = read_contract(contract, reject_duplicate_keys=True)
        if any(row[1] not in SCRIPT_LABELS for row in approved):
            raise ValueError("contract requires explicit zh-Hans or zh-Hant")
        if not candidate.is_file() or candidate.suffix.lower() != ".mkv":
            raise ValueError("expected a local Matroska .mkv file")
        actual = read_candidate(candidate)
        result = review(approved, actual, read_extracted(candidate, mkvmerge, mkvextract))
    except (OSError, ValueError, ZeroDivisionError, TypeError, AttributeError, KeyError,
            RecursionError, subprocess.SubprocessError):
        result = {"status": "unverified", "reason": "required script, role or cue evidence unavailable"}
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("contract", type=Path)
    p.add_argument("candidate", type=Path)
    p.add_argument("--mkvmerge", default="mkvmerge")
    p.add_argument("--mkvextract", default="mkvextract")
    a = p.parse_args(argv)
    result = review_file(a.contract, a.candidate, a.mkvmerge, a.mkvextract)
    print(json.dumps(result, indent=2))
    return {"matches": 0, "differs": 1, "unverified": 2}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
